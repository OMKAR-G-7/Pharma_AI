from contextlib import closing, nullcontext

from app.database.db import get_connection


def get_verified_purchase_history(customer_id, connection=None):

    if not customer_id:
        raise ValueError("Customer ID is required.")

    with (
        closing(get_connection())
        if connection is None
        else nullcontext(connection)
    ) as conn:

        rows = conn.execute("""
            SELECT
                o.order_id,
                oi.product_id,
                m.product_name,
                date(o.created_at) AS purchase_date,
                SUM(oi.quantity) AS quantity

            FROM orders o

            JOIN order_items oi
                ON oi.order_id = o.order_id

            JOIN medicines m
                ON m.product_id = oi.product_id

            JOIN customers c
                ON c.customer_id = o.customer_id

            WHERE o.customer_id = ?

              AND c.role = 'CUSTOMER'

              AND o.order_status IN (
                  'DELIVERED',
                  'COMPLETED'
              )

              AND m.is_active = 1

              AND oi.quantity > 0

              AND date(o.created_at) IS NOT NULL

              AND date(o.created_at) <= date('now')

                            AND (
                  SELECT COUNT(*)
                  FROM payment_transactions pt
                  WHERE pt.order_id = o.order_id
                    AND pt.payment_status = 'SUCCESS'
              ) = 1

              AND NOT EXISTS (
                  SELECT 1
                  FROM payment_reconciliation_holds h
                  WHERE h.order_id = o.order_id
                     OR h.cart_id = o.cart_id
              )


              AND EXISTS (
                  SELECT 1
                  FROM payment_transactions pt
                  WHERE pt.order_id = o.order_id
                    AND pt.payment_status = 'SUCCESS'
                    AND pt.currency = 'INR'
                    AND pt.amount = ROUND(o.total_amount * 100)
                    AND pt.amount > 0
                    AND pt.razorpay_payment_id IS NOT NULL
                    AND TRIM(pt.razorpay_payment_id) <> ''
              )

              AND NOT EXISTS (
                  SELECT 1
                  FROM refunds r
                  WHERE r.order_id = o.order_id
              )

            GROUP BY
                o.order_id,
                oi.product_id,
                m.product_name,
                date(o.created_at)

            ORDER BY
                purchase_date DESC,
                o.order_id DESC

        """, (customer_id,)).fetchall()

        return [dict(row) for row in rows]


def get_grouped_purchase_history(customer_id, connection=None):

    purchases = get_verified_purchase_history(
        customer_id,
        connection=connection
    )

    grouped = {}

    for purchase in purchases:

        product_id = purchase["product_id"]

        if product_id not in grouped:

            grouped[product_id] = {
                "product_id": product_id,
                "product_name": purchase["product_name"],
                "purchase_dates": [],
                "purchase_count": 0,
                "total_quantity": 0,
                "last_purchase_date": purchase["purchase_date"],
                "last_quantity": purchase["quantity"]
            }

        product = grouped[product_id]

        product["purchase_dates"].append(
            purchase["purchase_date"]
        )

        product["purchase_count"] += 1

        product["total_quantity"] += purchase["quantity"]

    return list(grouped.values())