from contextlib import closing
from decimal import Decimal, ROUND_HALF_UP

from app.database.db import get_connection

from app.config import (
    INVENTORY_MODE,
    ORDER_MANAGEMENT_MODE,
    ORDER_STAGE_INTERVAL
)

from app.services.notification_service import queue_notification

from app.services.reconciliation_guard_service import (
    ensure_no_reconciliation_hold
)

ORDER_TRANSITIONS = {
    "PROCESSING": "PACKED",
    "PACKED": "DISPATCHED",
    "DISPATCHED": "DELIVERED",
    "DELIVERED": "COMPLETED"
}


def get_admin_orders(
    search="",
    status="ALL",
    limit=20,
    offset=0
):

    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    query = """
        SELECT
            o.order_id,
            o.cart_id,
            o.customer_id,

            COALESCE(
                c.full_name,
                'Historical customer'
            ) AS customer_name,

            o.order_status,
            o.total_amount,
            o.created_at,

            (
                SELECT COUNT(*)
                FROM order_items oi
                WHERE oi.order_id = o.order_id
            ) AS item_count,

            COALESCE((
                SELECT pt.payment_status
                FROM payment_transactions pt
                WHERE pt.order_id = o.order_id
                ORDER BY pt.payment_record_id DESC
                LIMIT 1
            ), 'NOT_CREATED') AS payment_status,

            COALESCE((
                SELECT r.refund_status
                FROM refunds r
                WHERE r.order_id = o.order_id
            ), 'NONE') AS refund_status

        FROM orders o

        LEFT JOIN customers c
            ON c.customer_id = o.customer_id

        WHERE 1 = 1
    """

    params = []

    if search.strip():

        term = f"%{search.strip()}%"

        query += """
            AND (
                CAST(o.order_id AS TEXT) LIKE ?
                OR o.customer_id LIKE ?
                OR c.full_name LIKE ?
            )
        """

        params.extend([term, term, term])

    if status != "ALL":

        query += " AND o.order_status = ?"

        params.append(status)

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        total = conn.execute(
            f"SELECT COUNT(*) FROM ({query})",
            params
        ).fetchone()[0]

        rows = conn.execute(
            query + """
                ORDER BY o.order_id DESC
                LIMIT ? OFFSET ?
            """,
            params + [limit, offset]
        ).fetchall()

        statuses = conn.execute("""
            SELECT DISTINCT order_status
            FROM orders
            ORDER BY order_status
        """).fetchall()

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "statuses": [row[0] for row in statuses],
            "items": [dict(row) for row in rows]
        }


def get_admin_order_details(order_id):

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        order = conn.execute("""
            SELECT
                o.*,

                COALESCE(
                    c.full_name,
                    'Historical customer'
                ) AS customer_name,

                c.email,
                c.phone,
                c.address

            FROM orders o

            LEFT JOIN customers c
                ON c.customer_id = o.customer_id

            WHERE o.order_id = ?
        """, (order_id,)).fetchone()

        if not order:
            raise ValueError("Order not found.")

        items = conn.execute("""
            SELECT
                order_item_id,
                product_id,
                product_name,
                quantity,
                unit_price

            FROM order_items

            WHERE order_id = ?
        """, (order_id,)).fetchall()

        payments = conn.execute("""
            SELECT
                payment_record_id,
                razorpay_order_id,
                razorpay_payment_id,
                amount,
                currency,
                payment_status,
                created_at

            FROM payment_transactions

            WHERE order_id = ?
        """, (order_id,)).fetchall()

        prescriptions = conn.execute("""
            SELECT
                op.product_id,
                op.submission_id,
                ps.verification_status,
                ps.reviewed_at,
                ps.valid_until,
                ps.authorized_quantity,
                ps.used_quantity

            FROM order_prescriptions op

            JOIN prescription_submissions ps
                ON ps.submission_id = op.submission_id

            WHERE op.order_id = ?
        """, (order_id,)).fetchall()

        refund = conn.execute("""
            SELECT
                refund_id,
                amount,
                currency,
                refund_status,
                reason,
                created_at,
                processed_at

            FROM refunds

            WHERE order_id = ?
        """, (order_id,)).fetchone()

        history = conn.execute("""
            SELECT
                h.*,
                c.full_name AS changed_by_name

            FROM order_status_history h

            LEFT JOIN customers c
                ON c.customer_id = h.changed_by

            WHERE h.order_id = ?

            ORDER BY h.history_id DESC
        """, (order_id,)).fetchall()

        result = dict(order)
        result["address"] = result.get("delivery_address") or result.get("address")

        result["items"] = [
            dict(row) for row in items
        ]

        result["payments"] = [
            dict(row) for row in payments
        ]

        result["prescriptions"] = [
            dict(row) for row in prescriptions
        ]

        result["refund"] = (
            dict(refund) if refund else None
        )

        result["history"] = [
            dict(row) for row in history
        ]

        result["next_status"] = ORDER_TRANSITIONS.get(
            order["order_status"]
        )

        return result


def update_admin_order_status(
    order_id,
    admin_id,
    new_status,
    notes,
    *,
    automated=False,
    expected_status=None
):

    notes = notes.strip()

    if not 5 <= len(notes) <= 500:

        raise ValueError(
            "Notes must contain 5–500 characters."
        )

    with closing(get_connection()) as conn:

        conn.execute("PRAGMA foreign_keys = ON")

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            admin = conn.execute("""
                SELECT customer_id
                FROM customers
                WHERE customer_id = ?
                  AND role = 'ADMIN'
            """, (admin_id,)).fetchone()


            if automated:

                if (
                    INVENTORY_MODE != "DEMO"
                    or ORDER_MANAGEMENT_MODE != "AUTOMATIC_DEMO"
                    or admin_id != "SYSTEM_ORDER_AGENT"
                ):
                    raise PermissionError(
                        "Automatic order management is disabled."
                    )


                system_account = conn.execute("""
                    SELECT customer_id

                    FROM customers

                    WHERE customer_id = ?
                      AND role = 'SYSTEM'
                      AND password_hash IS NULL
                """, (admin_id,)).fetchone()

                if system_account is None:

                    raise PermissionError(
                        "Invalid system agent identity."
                    )


                automation = conn.execute("""
                    SELECT order_id
                    FROM order_automation
                    WHERE order_id = ?
                    AND automation_status = 'ACTIVE'
                    AND next_action_at <= CURRENT_TIMESTAMP
                """, (order_id,)).fetchone()

                if not automation:
                    raise ValueError(
                        "Order automation is not active or not due."
                    )

            else:

                if not admin or admin_id == "SYSTEM_ORDER_AGENT":
                    raise PermissionError(
                        "Administrator authorization required."
                    )

            order = conn.execute("""
                SELECT *
                FROM orders
                WHERE order_id = ?
            """, (order_id,)).fetchone()

            if not order:
                raise ValueError("Order not found.")

            ensure_no_reconciliation_hold(
                conn=conn,
                order_id=order_id,
                cart_id=order["cart_id"]
            )

            current_status = order["order_status"]

            if automated:

                if current_status != expected_status:
                    raise ValueError(
                        "Order status changed before automatic update."
                    )

                demo_items = conn.execute("""
                    SELECT
                        COUNT(*) AS total_items,

                        SUM(
                            CASE
                                WHEN i.inventory_source = 'SIMULATED'
                                AND m.product_name LIKE 'DEMO %'
                                THEN 1
                                ELSE 0
                            END
                        ) AS demo_items

                    FROM order_items oi

                    LEFT JOIN inventory i
                        ON i.product_id = oi.product_id

                    LEFT JOIN medicines m
                        ON m.product_id = oi.product_id

                    WHERE oi.order_id = ?
                """, (order_id,)).fetchone()

                if (
                    not demo_items["total_items"]
                    or demo_items["total_items"] != demo_items["demo_items"]
                ):
                    raise ValueError(
                        "Only simulated demo orders can advance automatically."
                    )

            if current_status == new_status:

                return {
                    "order_id": order_id,
                    "order_status": current_status,
                    "decision": "ALREADY_UPDATED"
                }

            allowed_status = ORDER_TRANSITIONS.get(
                current_status
            )

            if allowed_status != new_status:

                raise ValueError(
                    f"Invalid order transition: "
                    f"{current_status} -> {new_status}"
                )

            # Verify customer and checkout ownership.

            customer = conn.execute("""
                SELECT customer_id, address
                FROM customers
                WHERE customer_id = ?
                  AND role = 'CUSTOMER'
            """, (order["customer_id"],)).fetchone()

            if not customer:
                raise ValueError(
                    "Customer record requires verification."
                )

            cart = conn.execute("""
                SELECT cart_id
                FROM carts
                WHERE cart_id = ?
                  AND customer_id = ?
                  AND status = 'CHECKED_OUT'
            """, (
                order["cart_id"],
                order["customer_id"]
            )).fetchone()

            if not cart:
                raise ValueError(
                    "Order checkout has not been verified."
                )

            # Verify payment.

            payments = conn.execute("""
                SELECT *
                FROM payment_transactions
                WHERE order_id = ?
            """, (order_id,)).fetchall()

            if len(payments) != 1:
                raise ValueError(
                    "Payment requires manual verification."
                )

            payment = payments[0]

            expected_amount = int(
                (
                    Decimal(str(order["total_amount"])) * 100
                ).quantize(
                    Decimal("1"),
                    rounding=ROUND_HALF_UP
                )
            )

            if (
                expected_amount <= 0
                or payment["payment_status"] != "SUCCESS"
                or not payment["razorpay_payment_id"]
                or payment["currency"] != "INR"
                or payment["amount"] != expected_amount
            ):

                raise ValueError(
                    "Order payment has not been verified."
                )

            # Block orders associated with refunds.

            refund = conn.execute("""
                SELECT refund_id
                FROM refunds
                WHERE order_id = ?
            """, (order_id,)).fetchone()

            if refund:
                raise ValueError(
                    "Orders associated with refunds cannot advance."
                )

            # Verify prescription allocation.

            items = conn.execute("""
                SELECT
                    oi.order_item_id,
                    oi.product_id,
                    oi.quantity,

                    pp.prescription_required,

                    op.submission_id,

                    ps.verification_status,

                    pu.quantity AS allocated_quantity

                FROM order_items oi

                LEFT JOIN prescription_policies pp
                    ON pp.product_id = oi.product_id

                LEFT JOIN order_prescriptions op
                    ON op.order_id = oi.order_id
                   AND op.product_id = oi.product_id

                LEFT JOIN prescription_submissions ps
                    ON ps.submission_id = op.submission_id
                   AND ps.customer_id = ?
                   AND ps.product_id = oi.product_id
                   AND (
                       ps.cart_id = ?
                       OR ps.cart_id IS NULL
                   )

                LEFT JOIN prescription_usage pu
                    ON pu.order_item_id = oi.order_item_id
                   AND pu.submission_id = op.submission_id

                WHERE oi.order_id = ?
            """, (
                order["customer_id"],
                order["cart_id"],
                order_id
            )).fetchall()

            if not items:
                raise ValueError("Order has no items.")

            for item in items:

                if (
                    type(item["quantity"]) is not int
                    or item["quantity"] <= 0
                ):
                    raise ValueError(
                        "Invalid order item quantity."
                    )

                policy = item["prescription_required"]

                if policy not in ("TRUE", "FALSE"):

                    raise ValueError(
                        "Prescription policy requires verification."
                    )

                if (
                    policy == "TRUE"
                    or item["submission_id"] is not None
                ):

                    if (
                        item["verification_status"] != "APPROVED"
                        or item["allocated_quantity"] != item["quantity"]
                    ):

                        raise ValueError(
                            "Prescription allocation is incomplete."
                        )

            # Require delivery address before dispatch.

            if new_status == "DISPATCHED":

                if not ((order["delivery_address"] if "delivery_address" in order.keys() else None) or customer["address"] or "").strip():

                    raise ValueError(
                        "Delivery address is missing."
                    )

            # Update status atomically.

            cursor = conn.execute("""
                UPDATE orders

                SET order_status = ?

                WHERE order_id = ?
                  AND order_status = ?
            """, (
                new_status,
                order_id,
                current_status
            ))

            if cursor.rowcount != 1:

                raise ValueError(
                    "Order status changed. Refresh and try again."
                )

            cursor = conn.execute("""
                INSERT INTO order_status_history (
                    order_id,
                    previous_status,
                    new_status,
                    changed_by,
                    notes
                )

                VALUES (?, ?, ?, ?, ?)
            """, (
                order_id,
                current_status,
                new_status,
                admin_id,
                notes
            ))

            history_id = cursor.lastrowid

            notification_events = {
                "PACKED": "ORDER_PACKED",
                "DISPATCHED": "ORDER_DISPATCHED",
                "DELIVERED": "ORDER_DELIVERED",
                "COMPLETED": "ORDER_COMPLETED"
            }

            event_type = notification_events.get(
                new_status
            )

            if event_type:

                queue_notification(
                    conn=conn,
                    event_key=(
                        f"order:{order_id}:{new_status.lower()}"
                    ),
                    customer_id=order["customer_id"],
                    event_type=event_type,
                    order_id=order_id
                )

            conn.execute("""
                UPDATE order_automation

                SET automation_status = CASE
                        WHEN ? = 'COMPLETED'
                            THEN 'COMPLETED'
                        ELSE automation_status
                    END,

                    next_action_at = datetime(
                        'now',
                        ?
                    ),

                    updated_at = CURRENT_TIMESTAMP,

                    last_error = NULL

                WHERE order_id = ?
                AND automation_status = 'ACTIVE'
            """, (
                new_status,
                f"+{ORDER_STAGE_INTERVAL} seconds",
                order_id
            ))

            return {
                "history_id": history_id,
                "order_id": order_id,
                "previous_status": current_status,
                "order_status": new_status,
                "decision": "SUCCESS"
            }