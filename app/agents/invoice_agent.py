from contextlib import closing

from app.database.db import get_connection
from app.services.invoice_service import generate_invoice
from app.services.notification_service import queue_notification

class InvoiceAgent:

    def discover_orders(self):

        with closing(get_connection()) as conn:

            with conn:

                conn.execute("""
                    INSERT INTO invoice_jobs (
                        order_id,
                        job_status
                    )

                    SELECT
                        o.order_id,
                        'PENDING'

                    FROM orders o

                    JOIN customers c
                        ON c.customer_id = o.customer_id

                    WHERE o.order_status IN (
                        'PROCESSING',
                        'PACKED',
                        'DISPATCHED',
                        'DELIVERED',
                        'COMPLETED'
                    )

                      AND c.role = 'CUSTOMER'

                      AND EXISTS (
                          SELECT 1
                          FROM payment_transactions pt
                          WHERE pt.order_id = o.order_id
                            AND pt.payment_status = 'SUCCESS'
                      )

                      AND NOT EXISTS (
                          SELECT 1
                          FROM refunds r
                          WHERE r.order_id = o.order_id
                      )

                    ON CONFLICT(order_id) DO NOTHING
                """)

    def get_pending_jobs(self):

        with closing(get_connection()) as conn:

            rows = conn.execute("""
                SELECT order_id
                FROM invoice_jobs
                WHERE job_status = 'PENDING'
                ORDER BY order_id
                LIMIT 20
            """).fetchall()

            return [
                row["order_id"]
                for row in rows
            ]

    def process_order(self, order_id):

        result = generate_invoice(order_id)

        with closing(get_connection()) as conn:

            with conn:

                cursor = conn.execute("""
                    UPDATE invoice_jobs

                    SET job_status = 'COMPLETED',
                        attempts = attempts + 1,
                        last_error = NULL,
                        updated_at = CURRENT_TIMESTAMP

                    WHERE order_id = ?
                      AND job_status = 'PENDING'
                """, (order_id,))

                if cursor.rowcount == 1:

                    invoice = conn.execute("""
                        SELECT
                            i.customer_id,
                            i.invoice_number

                        FROM invoices i

                        JOIN orders o
                            ON o.order_id = i.order_id

                        WHERE i.order_id = ?

                          AND i.customer_id = o.customer_id

                          AND o.order_status IN (
                              'PROCESSING',
                              'PACKED',
                              'DISPATCHED',
                              'DELIVERED',
                              'COMPLETED'
                          )

                          AND EXISTS (
                              SELECT 1
                              FROM payment_transactions pt
                              WHERE pt.order_id = o.order_id
                                AND pt.payment_status = 'SUCCESS'
                          )

                          AND NOT EXISTS (
                              SELECT 1
                              FROM refunds r
                              WHERE r.order_id = o.order_id
                          )
                    """, (order_id,)).fetchone()

                    if invoice is None:

                        raise ValueError(
                            "Eligible invoice not found."
                        )

                    queue_notification(
                        conn=conn,
                        event_key=f"invoice:{order_id}:generated",
                        customer_id=invoice["customer_id"],
                        event_type="INVOICE_GENERATED",
                        order_id=order_id
                    )

        return result

    def record_failure(
        self,
        order_id,
        error,
        permanent=False
    ):

        with closing(get_connection()) as conn:

            with conn:

                conn.execute("""
                    UPDATE invoice_jobs

                    SET attempts = attempts + 1,

                        last_error = ?,

                        job_status = CASE
                            WHEN ? = 1
                              OR attempts + 1 >= 3
                            THEN 'REVIEW_REQUIRED'
                            ELSE 'PENDING'
                        END,

                        updated_at = CURRENT_TIMESTAMP

                    WHERE order_id = ?
                      AND job_status = 'PENDING'
                """, (
                    type(error).__name__,
                    int(permanent),
                    order_id
                ))