from contextlib import closing

from app.config import (
    INVENTORY_MODE,
    ORDER_MANAGEMENT_MODE,
    ORDER_STAGE_INTERVAL
)

from app.database.db import get_connection

from app.services.admin_order_service import (
    ORDER_TRANSITIONS,
    update_admin_order_status
)

from app.services.agent_monitor import monitor_agent

SYSTEM_AGENT_ID = "SYSTEM_ORDER_AGENT"


class OrderManagementAgent:

    def is_enabled(self):

        return (
            INVENTORY_MODE == "DEMO"
            and ORDER_MANAGEMENT_MODE == "AUTOMATIC_DEMO"
        )

    def enroll_order(self, order_id):

        if not self.is_enabled():
            return False

        with closing(get_connection()) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                order = conn.execute("""
                    SELECT order_id, order_status
                    FROM orders
                    WHERE order_id = ?
                """, (order_id,)).fetchone()

                if not order:
                    raise ValueError("Order not found.")

                if order["order_status"] != "PROCESSING":
                    return False

                items = conn.execute("""
                    SELECT
                        m.product_name,
                        i.inventory_source

                    FROM order_items oi

                    LEFT JOIN medicines m
                        ON m.product_id = oi.product_id

                    LEFT JOIN inventory i
                        ON i.product_id = oi.product_id

                    WHERE oi.order_id = ?
                """, (order_id,)).fetchall()

                if not items:
                    return False

                if any(
                    not (item["product_name"] or "").startswith("DEMO ")
                    or item["inventory_source"] != "SIMULATED"
                    for item in items
                ):
                    return False

                cursor = conn.execute("""
                    INSERT INTO order_automation (
                        order_id,
                        automation_status,
                        next_action_at
                    )

                    VALUES (
                        ?,
                        'ACTIVE',
                        datetime('now', ?)
                    )

                    ON CONFLICT(order_id) DO NOTHING
                """, (
                    order_id,
                    f"+{ORDER_STAGE_INTERVAL} seconds"
                ))

                return cursor.rowcount == 1



    def get_unenrolled_orders(self):

        if not self.is_enabled():
            return []

        with closing(get_connection()) as conn:

            rows = conn.execute("""
                SELECT o.order_id

                FROM orders o

                LEFT JOIN order_automation a
                    ON a.order_id = o.order_id

                WHERE o.order_status = 'PROCESSING'

                  AND a.order_id IS NULL

                  AND EXISTS (
                      SELECT 1
                      FROM order_items oi
                      WHERE oi.order_id = o.order_id
                  )

                  AND NOT EXISTS (
                      SELECT 1

                      FROM order_items oi

                      LEFT JOIN medicines m
                          ON m.product_id = oi.product_id

                      LEFT JOIN inventory i
                          ON i.product_id = oi.product_id

                        LEFT JOIN prescription_policies pp
                            ON pp.product_id = oi.product_id

                      WHERE oi.order_id = o.order_id

                        AND (
                            COALESCE(m.product_name, '')
                                NOT LIKE 'DEMO %'

                            OR COALESCE(i.inventory_source, '')
                                <> 'SIMULATED'

                            OR COALESCE(pp.prescription_required, 'UNKNOWN')
                                NOT IN ('TRUE', 'FALSE')
                        )
                  )

                ORDER BY o.order_id

                LIMIT 50
            """).fetchall()

            return [dict(row) for row in rows]


    def get_pending_orders(self):

        if not self.is_enabled():
            return []

        with closing(get_connection()) as conn:

            rows = conn.execute("""
                SELECT
                    o.order_id,
                    o.order_status

                FROM order_automation a

                JOIN orders o
                    ON o.order_id = a.order_id

                WHERE a.automation_status = 'ACTIVE'

                  AND a.next_action_at <= CURRENT_TIMESTAMP

                ORDER BY a.next_action_at

                LIMIT 50
            """).fetchall()

            return [dict(row) for row in rows]

    @monitor_agent("OrderManagementAgent", "PROCESS_ORDERS")
    def process_order(self, order):

        if not self.is_enabled():
            return {"decision": "DISABLED"}

        order_id = order["order_id"]

        current_status = order["order_status"]

        next_status = ORDER_TRANSITIONS.get(
            current_status
        )

        if not next_status:

            self.mark_review_required(
                order_id,
                "Order is no longer eligible for automatic progression."
            )

            return {"decision": "REVIEW_REQUIRED"}

        return update_admin_order_status(
            order_id=order_id,
            admin_id=SYSTEM_AGENT_ID,
            new_status=next_status,
            notes=(
                f"SIMULATED DEMO: Order Management Agent "
                f"advanced {current_status} to {next_status}."
            ),
            automated=True,
            expected_status=current_status
        )

    def mark_review_required(self, order_id, error):

        with closing(get_connection()) as conn:

            with conn:

                conn.execute("""
                    UPDATE order_automation

                    SET automation_status = 'REVIEW_REQUIRED',

                        last_error = ?,

                        updated_at = CURRENT_TIMESTAMP

                    WHERE order_id = ?

                      AND automation_status = 'ACTIVE'
                """, (
                    str(error)[:500],
                    order_id
                ))