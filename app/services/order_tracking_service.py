from contextlib import closing

from app.database.db import get_connection
from app.services.invoice_service import (
    INVOICE_DIR,
    INVOICE_ELIGIBLE_STATUSES
)


DELIVERY_STAGES = [
    "PROCESSING",
    "PACKED",
    "DISPATCHED",
    "DELIVERED",
    "COMPLETED"
]


STATUS_MESSAGES = {
    "PENDING": "Your order is awaiting payment.",
    "PAYMENT_INIT_FAILED": "Payment initialization failed.",
    "PAID": "Payment received. Order validation is pending.",
    "PENDING_PRESCRIPTION_REVIEW": "Your prescription is being reviewed by a pharmacist.",
    "READY_FOR_FULFILLMENT": "Your order is ready for processing.",
    "PROCESSING": "Your order is being prepared.",
    "PACKED": "Your medicines have been packed.",
    "DISPATCHED": "Your order has been dispatched.",
    "DELIVERED": "Your order has been delivered.",
    "COMPLETED": "Your order is complete.",
    "REFUND_PENDING": "Your refund requires processing.",
    "REFUND_INITIATED": "Your refund has been initiated.",
    "REFUNDED": "Your refund has been processed.",
    "CANCELLED": "Your order has been cancelled."
}


def build_order_tracking(conn, order):

    order_id = order["order_id"]

    customer_id = order["customer_id"]

    status = order["order_status"]

    items = conn.execute("""
        SELECT
            product_id,
            product_name,
            quantity,
            unit_price
        FROM order_items
        WHERE order_id = ?
        ORDER BY order_item_id
    """, (order_id,)).fetchall()

    payment = conn.execute("""
        SELECT
            payment_status,
            amount,
            currency,
            created_at
        FROM payment_transactions
        WHERE order_id = ?
        ORDER BY payment_record_id DESC
        LIMIT 1
    """, (order_id,)).fetchone()

    prescriptions = conn.execute("""
        SELECT
            op.product_id,
            m.product_name,
            ps.verification_status,
            ps.submitted_at,
            ps.reviewed_at

        FROM order_prescriptions op

        JOIN prescription_submissions ps
            ON ps.submission_id = op.submission_id
            AND ps.customer_id = ?
            AND ps.product_id = op.product_id

        JOIN medicines m
            ON m.product_id = op.product_id

        WHERE op.order_id = ?
    """, (customer_id, order_id)).fetchall()

    refund = conn.execute("""
        SELECT
            refund_status,
            amount,
            currency,
            created_at,
            processed_at
        FROM refunds
        WHERE order_id = ?
    """, (order_id,)).fetchone()

    history = conn.execute("""
        SELECT
            previous_status,
            new_status,
            created_at
        FROM order_status_history
        WHERE order_id = ?
        ORDER BY history_id
    """, (order_id,)).fetchall()

    automation = conn.execute("""
        SELECT automation_status
        FROM order_automation
        WHERE order_id = ?
    """, (order_id,)).fetchone()

    invoice = conn.execute("""
        SELECT invoice_number
        FROM invoices
        WHERE order_id = ?
          AND customer_id = ?
    """, (order_id, customer_id)).fetchone()

    invoice_available = (
        invoice is not None
        and refund is None
        and status in INVOICE_ELIGIBLE_STATUSES
        and payment is not None
        and payment["payment_status"] == "SUCCESS"
        and (
            INVOICE_DIR / f"PA-{order_id:06d}.pdf"
        ).is_file()
    )

    history_dates = {
        row["new_status"]: row["created_at"]
        for row in history
    }

    timeline = [
        {
            "stage": "ORDER_PLACED",
            "label": "Order Placed",
            "state": "DONE",
            "timestamp": order["created_at"]
        }
    ]

    payment_status = (
        payment["payment_status"]
        if payment else "NOT_CREATED"
    )

    payment_completed = payment_status in (
        "SUCCESS",
        "REFUNDED"
    )

    timeline.append({
        "stage": "PAYMENT",
        "label": "Payment",
        "state": (
            "DONE" if payment_completed
            else "FAILED" if payment_status == "FAILED"
            or status == "PAYMENT_INIT_FAILED"
            else "PENDING"
        ),
        "timestamp": None
    })

    if prescriptions:

        prescription_statuses = [
            row["verification_status"]
            for row in prescriptions
        ]

        if "REJECTED" in prescription_statuses:

            prescription_state = "FAILED"

        elif all(
            value == "APPROVED"
            for value in prescription_statuses
        ):

            prescription_state = "DONE"

        else:

            prescription_state = "PENDING"

        timeline.append({
            "stage": "PRESCRIPTION_REVIEW",
            "label": "Prescription Review",
            "state": prescription_state,
            "timestamp": None
        })

    if refund:

        refund_status = refund["refund_status"]

        timeline.extend([
            {
                "stage": "REFUND_REQUESTED",
                "label": "Refund Requested",
                "state": "DONE",
                "timestamp": refund["created_at"]
            },
            {
                "stage": "REFUND_PROCESSED",
                "label": "Refund Processed",
                "state": (
                    "DONE"
                    if refund_status == "PROCESSED"
                    else "PENDING"
                ),
                "timestamp": refund["processed_at"]
            }
        ])

    elif status == "CANCELLED":

        timeline.append({
            "stage": "CANCELLED",
            "label": "Order Cancelled",
            "state": "FAILED",
            "timestamp": history_dates.get("CANCELLED")
        })

    else:

        current_index = (
            DELIVERY_STAGES.index(status)
            if status in DELIVERY_STAGES
            else -1
        )

        for index, stage in enumerate(DELIVERY_STAGES):

            if index < current_index:

                state = "DONE"

            elif index == current_index:

                state = (
                    "DONE"
                    if stage in ("DELIVERED", "COMPLETED")
                    else "CURRENT"
                )

            else:

                state = "PENDING"

            timeline.append({
                "stage": stage,
                "label": stage.replace("_", " ").title(),
                "state": state,
                "timestamp": history_dates.get(stage)
            })

    return {
        "order_id": order_id,
        "order_status": status,
        "status_message": STATUS_MESSAGES.get(
            status,
            "Your order status is being updated."
        ),
        "total_amount": order["total_amount"],
        "created_at": order["created_at"],
        "currency": "INR",
        "payment_mode": "TEST",
        "simulated_delivery": automation is not None,
        "automation_status": (
            automation["automation_status"]
            if automation else None
        ),
        "payment_status": payment_status,
        "payment": dict(payment) if payment else None,
        "items": [dict(row) for row in items],
        "prescriptions": [
            dict(row) for row in prescriptions
        ],
        "refund": dict(refund) if refund else None,
        "invoice_available": invoice_available,
        "invoice_number": (
            invoice["invoice_number"]
            if invoice_available else None
        ),
        "timeline": timeline
    }


def get_customer_order_tracking(customer_id, order_id):

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        order = conn.execute("""
            SELECT
                order_id,
                customer_id,
                order_status,
                total_amount,
                created_at
            FROM orders
            WHERE order_id = ?
              AND customer_id = ?
        """, (order_id, customer_id)).fetchone()

        if not order:

            raise ValueError("Order not found.")

        return build_order_tracking(conn, order)


def get_customer_tracking_orders(
    customer_id,
    limit=20,
    offset=0
):

    limit = max(1, min(limit, 50))

    offset = max(0, offset)

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        total = conn.execute("""
            SELECT COUNT(*)
            FROM orders
            WHERE customer_id = ?
        """, (customer_id,)).fetchone()[0]

        orders = conn.execute("""
            SELECT
                order_id,
                customer_id,
                order_status,
                total_amount,
                created_at
            FROM orders
            WHERE customer_id = ?
            ORDER BY order_id DESC
            LIMIT ? OFFSET ?
        """, (
            customer_id,
            limit,
            offset
        )).fetchall()

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "orders": [
                build_order_tracking(conn, order)
                for order in orders
            ]
        }