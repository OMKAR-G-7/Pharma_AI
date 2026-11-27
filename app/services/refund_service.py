from contextlib import closing

from app.database.db import get_connection
from app.services.payment_service import client
from app.services.notification_service import queue_notification


def queue_refund_notifications(
    conn,
    refund,
    refund_status
):

    if refund_status not in {
        "INITIATED",
        "PROCESSED"
    }:
        return

    order_id = refund["order_id"]
    refund_id = refund["refund_id"]

    order = conn.execute("""
        SELECT customer_id
        FROM orders
        WHERE order_id = ?
    """, (order_id,)).fetchone()

    if order is None:
        raise ValueError("Refund order not found.")

    queue_notification(
        conn=conn,
        event_key=f"refund:{refund_id}:initiated",
        customer_id=order["customer_id"],
        event_type="REFUND_INITIATED",
        order_id=order_id
    )

    if refund_status == "PROCESSED":

        queue_notification(
            conn=conn,
            event_key=f"refund:{refund_id}:completed",
            customer_id=order["customer_id"],
            event_type="REFUND_COMPLETED",
            order_id=order_id
        )

def queue_refund(conn, order_id: int, reason: str):
    """
    Queue a full refund for a successfully captured payment.
    Uses the caller's database transaction.
    """

    payment = conn.execute("""
        SELECT
            payment_record_id,
            razorpay_payment_id,
            amount,
            currency,
            payment_status
        FROM payment_transactions
        WHERE order_id = ?
    """, (order_id,)).fetchall()

    if len(payment) != 1:
        raise ValueError(
            "Payment reconciliation required."
        )

    payment = payment[0]

    existing = conn.execute("""
        SELECT *
        FROM refunds
        WHERE order_id = ?
    """, (order_id,)).fetchone()

    if existing:
        return dict(existing)

    if (
        payment["payment_status"] != "SUCCESS"
        or not payment["razorpay_payment_id"]
    ):
        raise ValueError(
            "No verified captured payment available for refund."
        )

    conn.execute("""
        INSERT INTO refunds (
            order_id,
            payment_record_id,
            razorpay_payment_id,
            amount,
            currency,
            reason,
            refund_status
        )
        VALUES (?, ?, ?, ?, ?, ?, 'PENDING')
    """, (
        order_id,
        payment["payment_record_id"],
        payment["razorpay_payment_id"],
        payment["amount"],
        payment["currency"],
        reason
    ))

    conn.execute("""
        UPDATE orders
        SET order_status = 'REFUND_PENDING'
        WHERE order_id = ?
    """, (order_id,))

    refund = conn.execute("""
        SELECT *
        FROM refunds
        WHERE order_id = ?
    """, (order_id,)).fetchone()

    return dict(refund)


def get_refund_by_order(order_id: int):

    with closing(get_connection()) as conn:

        refund = conn.execute("""
            SELECT *
            FROM refunds
            WHERE order_id = ?
        """, (order_id,)).fetchone()

        return dict(refund) if refund else None


def get_pending_refunds():

    with closing(get_connection()) as conn:

        refunds = conn.execute("""
            SELECT *
            FROM refunds
            WHERE refund_status = 'PENDING'
            ORDER BY refund_id ASC
        """).fetchall()

        return [dict(refund) for refund in refunds]


def execute_refund(refund_id: int):

    from app.services.payment_service import KEY_ID

    if not KEY_ID or not KEY_ID.startswith("rzp_test_"):
        raise RuntimeError(
            "Refund execution is restricted to Razorpay test mode."
        )

    # Claim the refund to prevent concurrent execution.
    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            refund = conn.execute("""
                SELECT *
                FROM refunds
                WHERE refund_id = ?
            """, (refund_id,)).fetchone()

            if refund is None:
                raise ValueError("Refund not found.")

            if refund["refund_status"] != "PENDING":
                return dict(refund)

            refund = dict(refund)

            conn.execute("""
                UPDATE refunds
                SET refund_status = 'PROCESSING',
                    updated_at = CURRENT_TIMESTAMP
                WHERE refund_id = ?
                  AND refund_status = 'PENDING'
            """, (refund_id,))

    try:

        # Request a full refund from Razorpay.
        response = client.payment.refund(
            refund["razorpay_payment_id"],
            {
                "amount": refund["amount"],
                "speed": "normal",
                "receipt": f"PA-REFUND-{refund_id}"
            }
        )

        razorpay_refund_id = response["id"]
        provider_status = response.get("status")

        if (
            response.get("payment_id")
            != refund["razorpay_payment_id"]
            or response.get("amount") != refund["amount"]
            or response.get("currency") != refund["currency"]
        ):
            raise ValueError("Refund response mismatch.")

        if provider_status == "processed":
            refund_status = "PROCESSED"
            order_status = "REFUNDED"

        elif provider_status == "pending":
            refund_status = "INITIATED"
            order_status = "REFUND_INITIATED"

        elif provider_status == "failed":
            refund_status = "FAILED"
            order_status = "REFUND_PENDING"

        else:
            raise ValueError("Unknown Razorpay refund status.")

        with closing(get_connection()) as conn:
            with conn:

                conn.execute("BEGIN IMMEDIATE")

                conn.execute("""
                    UPDATE refunds
                    SET razorpay_refund_id = ?,
                        refund_status = ?,
                        updated_at = CURRENT_TIMESTAMP,
                        processed_at = CASE
                            WHEN ? = 'PROCESSED'
                            THEN CURRENT_TIMESTAMP
                            ELSE processed_at
                        END
                    WHERE refund_id = ?
                """, (
                    razorpay_refund_id,
                    refund_status,
                    refund_status,
                    refund_id
                ))

                conn.execute("""
                    UPDATE orders
                    SET order_status = ?
                    WHERE order_id = ?
                """, (
                    order_status,
                    refund["order_id"]
                ))

                if refund_status == "PROCESSED":

                    conn.execute("""
                        UPDATE payment_transactions
                        SET payment_status = 'REFUNDED'
                        WHERE payment_record_id = ?
                          AND payment_status = 'SUCCESS'
                    """, (
                        refund["payment_record_id"],
                    ))

                queue_refund_notifications(
                    conn,
                    refund,
                    refund_status
                )

        return get_refund_by_order(refund["order_id"])

    except Exception as exc:

        # Do not automatically retry an uncertain refund.
        # Razorpay may already have accepted the request.

        with closing(get_connection()) as conn:
            with conn:

                conn.execute("""
                    UPDATE refunds
                    SET refund_status = 'RECONCILIATION_REQUIRED',
                        failure_reason = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE refund_id = ?
                      AND refund_status = 'PROCESSING'
                """, (
                    type(exc).__name__,
                    refund_id
                ))

        raise

def reconcile_refund(refund_id: int):

    from app.services.payment_service import client

    with closing(get_connection()) as conn:

        refund = conn.execute("""
            SELECT *
            FROM refunds
            WHERE refund_id = ?
        """, (refund_id,)).fetchone()

        if refund is None:
            raise ValueError("Refund not found.")

        refund = dict(refund)

    if refund["refund_status"] == "PROCESSED":
        return refund

    if refund["refund_status"] not in {
        "INITIATED",
        "PROCESSING",
        "RECONCILIATION_REQUIRED",
        "FAILED"
    }:
        return refund

    if not refund["razorpay_refund_id"]:
        raise ValueError(
            "Provider refund ID missing. "
            "Manual reconciliation required. Do not retry."
        )

    response = client.refund.fetch(
        refund["razorpay_refund_id"]
    )

    if (
        response.get("id") != refund["razorpay_refund_id"]
        or response.get("payment_id") != refund["razorpay_payment_id"]
        or response.get("amount") != refund["amount"]
        or response.get("currency") != refund["currency"]
    ):
        raise ValueError("Refund verification mismatch.")

    status_mapping = {
        "processed": ("PROCESSED", "REFUNDED"),
        "pending": ("INITIATED", "REFUND_INITIATED"),
        "failed": ("FAILED", "REFUND_PENDING")
    }

    provider_status = response.get("status")

    if provider_status not in status_mapping:
        raise ValueError("Unknown provider refund status.")

    refund_status, order_status = status_mapping[provider_status]

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            current = conn.execute("""
                SELECT *
                FROM refunds
                WHERE refund_id = ?
            """, (refund_id,)).fetchone()

            if current is None:
                raise ValueError("Refund not found.")

            if current["refund_status"] == "PROCESSED":
                return dict(current)

            if (
                current["refund_status"] != refund["refund_status"]
                or current["razorpay_refund_id"]
                != refund["razorpay_refund_id"]
            ):
                raise ValueError(
                    "Refund changed during reconciliation."
                )

            conn.execute("""
                UPDATE refunds
                SET refund_status = ?,
                    failure_reason = NULL,
                    updated_at = CURRENT_TIMESTAMP,
                    processed_at = CASE
                        WHEN ? = 'PROCESSED'
                        THEN CURRENT_TIMESTAMP
                        ELSE processed_at
                    END
                WHERE refund_id = ?
            """, (
                refund_status,
                refund_status,
                refund_id
            ))

            conn.execute("""
                UPDATE orders
                SET order_status = ?
                WHERE order_id = ?
            """, (
                order_status,
                refund["order_id"]
            ))

            if refund_status == "PROCESSED":

                conn.execute("""
                    UPDATE payment_transactions
                    SET payment_status = 'REFUNDED'
                    WHERE payment_record_id = ?
                      AND payment_status = 'SUCCESS'
                """, (
                    refund["payment_record_id"],
                ))

            queue_refund_notifications(
                conn,
                refund,
                refund_status
            )

    return get_refund_by_order(refund["order_id"])


def recover_interrupted_refunds():

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            cursor = conn.execute("""
                UPDATE refunds
                SET refund_status = 'RECONCILIATION_REQUIRED',
                    failure_reason = 'Interrupted refund execution',
                    updated_at = CURRENT_TIMESTAMP
                WHERE refund_status = 'PROCESSING'
                  AND updated_at <= datetime('now', '-30 minutes')
            """)

            recovered_count = cursor.rowcount

    return {
        "recovered_count": recovered_count,
        "message": (
            "Interrupted refunds marked for reconciliation."
        )
    }


def get_refunds_requiring_reconciliation():

    with closing(get_connection()) as conn:

        refunds = conn.execute("""
            SELECT *
            FROM refunds
            WHERE refund_status IN (
                'INITIATED',
                'RECONCILIATION_REQUIRED',
                'FAILED'
            )
            ORDER BY refund_id ASC
        """).fetchall()

        return [dict(refund) for refund in refunds]