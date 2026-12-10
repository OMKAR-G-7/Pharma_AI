from contextlib import closing

from app.database.db import get_connection
from app.services.financial_service import calculate_financials

LOW_STOCK_THRESHOLD = 5


def get_admin_dashboard():

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        def scalar(query, params=()):

            return conn.execute(
                query, params
            ).fetchone()[0]

        total_customers = scalar("""
            SELECT COUNT(*)
            FROM customers
            WHERE role = 'CUSTOMER'
        """)

        total_medicines = scalar("""
            SELECT COUNT(*)
            FROM medicines
            WHERE is_active = 1
        """)

        total_orders = scalar("""
            SELECT COUNT(*) FROM orders
        """)

        pending_orders = scalar("""
            SELECT COUNT(*)
            FROM orders
            WHERE order_status IN (
                'PENDING',
                'PENDING_PRESCRIPTION_REVIEW',
                'READY_FOR_FULFILLMENT',
                'PROCESSING',
                'PACKED',
                'DISPATCHED',
                'DELIVERED'
            )
        """)

        pending_prescriptions = scalar("""
            SELECT COUNT(*)
            FROM prescription_submissions
            WHERE verification_status IN (
                'SUBMITTED',
                'UNDER_REVIEW'
            )
        """)

        low_stock = scalar("""
            SELECT COUNT(*)
            FROM inventory i
            JOIN medicines m
                ON m.product_id = i.product_id
            WHERE m.is_active = 1
              AND i.stock_quantity BETWEEN 1 AND ?
              AND i.inventory_source IN (
                  'REAL', 'SIMULATED'
              )
        """, (LOW_STOCK_THRESHOLD,))

        out_of_stock = scalar("""
            SELECT COUNT(*)
            FROM inventory i
            JOIN medicines m
                ON m.product_id = i.product_id
            WHERE m.is_active = 1
              AND i.stock_quantity = 0
              AND i.inventory_source IN (
                  'REAL', 'SIMULATED'
              )
        """)

        gross_payments = scalar("""
            SELECT COALESCE(SUM(pt.amount), 0)
            FROM payment_transactions pt
            JOIN orders o
                ON o.order_id = pt.order_id
            WHERE pt.payment_status IN (
                'SUCCESS', 'REFUNDED'
            )
              AND pt.currency = 'INR'
        """)

        processed_refunds = scalar("""
            SELECT COALESCE(SUM(amount), 0)
            FROM refunds
            WHERE refund_status = 'PROCESSED'
              AND currency = 'INR'
        """)

        pending_refunds = scalar("""
            SELECT COALESCE(SUM(amount), 0)
            FROM refunds
            WHERE refund_status != 'PROCESSED'
              AND currency = 'INR'
        """)

        order_statuses = conn.execute("""
            SELECT order_status AS status,
                   COUNT(*) AS total
            FROM orders
            GROUP BY order_status
            ORDER BY total DESC
        """).fetchall()

        inventory_sources = conn.execute("""
            SELECT inventory_source AS source,
                   COUNT(*) AS total
            FROM inventory
            GROUP BY inventory_source
        """).fetchall()

        recent_orders = conn.execute("""
            SELECT
                o.order_id,
                o.customer_id,
                COALESCE(
                    c.full_name,
                    'Historical customer'
                ) AS customer_name,
                o.order_status,
                o.total_amount,
                o.created_at

            FROM orders o

            LEFT JOIN customers c
                ON c.customer_id = o.customer_id

            ORDER BY o.order_id DESC
            LIMIT 10
        """).fetchall()

        stock_alerts = conn.execute("""
            SELECT
                m.product_id,
                m.product_name,
                i.stock_quantity,
                i.inventory_source

            FROM inventory i

            JOIN medicines m
                ON m.product_id = i.product_id

            WHERE m.is_active = 1
              AND i.stock_quantity BETWEEN 0 AND ?
              AND i.inventory_source IN (
                  'REAL', 'SIMULATED'
              )

            ORDER BY i.stock_quantity ASC,
                     m.product_name ASC

            LIMIT 20
        """, (LOW_STOCK_THRESHOLD,)).fetchall()

        return {
            "statistics": {
                "total_customers": total_customers,
                "total_medicines": total_medicines,
                "total_orders": total_orders,
                "pending_orders": pending_orders,
                "pending_prescriptions": pending_prescriptions,
                "low_stock": low_stock,
                "out_of_stock": out_of_stock
            },

            "financials": calculate_financials(conn),

            "order_statuses": [
                dict(row) for row in order_statuses
            ],

            "inventory_sources": [
                dict(row) for row in inventory_sources
            ],

            "recent_orders": [
                dict(row) for row in recent_orders
            ],

            "stock_alerts": [
                dict(row) for row in stock_alerts
            ]
        }