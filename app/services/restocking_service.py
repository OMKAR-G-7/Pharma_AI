from contextlib import closing


from app.config import (
    INVENTORY_MODE,
    INVENTORY_WORKER_ENABLED,
    AUTO_RESTOCK_ENABLED
)

from app.database.migrate_inventory_automation import (
    SYSTEM_INVENTORY_AGENT_ID
)


from app.database.db import get_connection

from app.agents.inventory_forecasting_agent import (
    inventory_forecasting_agent
)


MAX_RESTOCK_QUANTITY = 100
MAX_AUTOMATIC_RESTOCKS_PER_DAY = 10
MAX_AUTOMATIC_UNITS_PER_DAY = 500


def require_admin_account(conn, admin_id):

    admin = conn.execute("""
        SELECT customer_id
        FROM customers
        WHERE customer_id = ?
          AND role = 'ADMIN'
    """, (admin_id,)).fetchone()

    if admin is None:
        raise PermissionError(
            "Administrator authorization required."
        )


def get_restock_proposals(status="PENDING"):

    if status not in {
        "ALL",
        "PENDING",
        "APPLIED",
        "REJECTED",
        "CANCELLED"
    }:
        raise ValueError("Invalid proposal status.")

    query = """
        SELECT
            p.*,
            m.product_name,
            i.stock_quantity AS current_stock

        FROM restock_proposals p

        JOIN medicines m
            ON m.product_id = p.product_id

        LEFT JOIN inventory i
            ON i.product_id = p.product_id

        WHERE 1 = 1
    """

    params = []

    if status != "ALL":

        query += " AND p.status = ?"
        params.append(status)

    query += """
        ORDER BY p.proposal_id DESC
        LIMIT 200
    """

    with closing(get_connection()) as conn:

        rows = conn.execute(
            query, params
        ).fetchall()

        return [dict(row) for row in rows]


def apply_restock_proposal(
    proposal_id,
    admin_id,
    *,
    automated=False
):

    if INVENTORY_MODE != "DEMO":
        raise ValueError(
            "Simulated restocking requires DEMO mode."
        )

    if (
    type(proposal_id) is not int
    or not 1 <= proposal_id <= 9223372036854775807
):
        raise ValueError("Invalid proposal ID.")

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            if automated:

                if (
                    INVENTORY_MODE != "DEMO"
                    or not INVENTORY_WORKER_ENABLED
                    or not AUTO_RESTOCK_ENABLED
                    or admin_id != SYSTEM_INVENTORY_AGENT_ID
                ):
                    raise PermissionError(
                        "Automatic restocking is disabled."
                    )

                account = conn.execute("""
                    SELECT role, password_hash
                    FROM customers
                    WHERE customer_id = ?
                """, (admin_id,)).fetchone()

                if (
                    account is None
                    or account["role"] != "SYSTEM"
                    or account["password_hash"] is not None
                ):
                    raise PermissionError(
                        "Invalid inventory system-agent identity."
                    )

            else:

                require_admin_account(conn, admin_id)

            proposal = conn.execute("""
                SELECT *
                FROM restock_proposals
                WHERE proposal_id = ?
            """, (proposal_id,)).fetchone()

            if proposal is None:
                raise ValueError("Proposal not found.")

            if proposal["status"] == "APPLIED":

                return {
                    "proposal_id": proposal_id,
                    "decision": "ALREADY_APPLIED",
                    "inventory_modified": False
                }

            if proposal["status"] != "PENDING":
                raise ValueError(
                    "Proposal is no longer pending."
                )

            if proposal["inventory_source"] != "SIMULATED":
                raise ValueError(
                    "Only simulated inventory is supported."
                )

            product_id = proposal["product_id"]

            item = conn.execute("""
                SELECT
                    m.product_name,
                    i.stock_quantity,
                    i.inventory_source

                FROM medicines m

                JOIN inventory i
                    ON i.product_id = m.product_id

                WHERE m.product_id = ?
                  AND m.is_active = 1

            """, (product_id,)).fetchone()

            if item is None:
                raise ValueError(
                    "Active inventory item not found."
                )

            if item["inventory_source"] != "SIMULATED":
                raise ValueError(
                    "Real inventory cannot be modified."
                )

            previous_quantity = item["stock_quantity"]

            if (
                type(previous_quantity) is not int
                or previous_quantity < 0
            ):
                raise ValueError("Invalid current stock.")

            if previous_quantity != proposal["stock_at_creation"]:
                raise ValueError(
                    "Stock has changed. Run forecasting again."
                )

            # Recalculate using current database information.

            forecasts = (
                inventory_forecasting_agent.analyze_inventory(
                    conn
                )
            )

            forecast = next(
                (
                    row for row in forecasts
                    if row["product_id"] == product_id
                ),
                None
            )

            if forecast is None:
                raise ValueError("Forecast unavailable.")

            if (
                forecast["confidence"] not in {
                    "MEDIUM", "HIGH"
                }
                or forecast["requires_review"]
                or forecast.get("demand_days", 0) < 5
                or (forecast.get("average_daily_demand") or 0) <= 0
                or forecast.get("data_source") != "VERIFIED_COMPLETED_ORDERS"
                or forecast["status"] not in {
                    "OUT_OF_STOCK",
                    "RESTOCK_REQUIRED"
                }
            ):
                raise ValueError(
                    "Current forecast does not permit restocking."
                )

            quantity = proposal["proposed_quantity"]

            expected_quantity = min(
                forecast["suggested_restock_quantity"],
                MAX_RESTOCK_QUANTITY
            )

            if (
                quantity != expected_quantity
                or not 1 <= quantity <= MAX_RESTOCK_QUANTITY
            ):
                raise ValueError(
                    "Restock quantity changed. Refresh forecasts."
                )

            new_quantity = previous_quantity + quantity

            if automated:

                if not item["product_name"].startswith("DEMO "):

                    raise ValueError(
                        "Automatic replenishment is restricted "
                        "to demonstration products."
                    )

                if forecast["confidence"] != "HIGH":

                    raise ValueError(
                        "Automatic replenishment requires HIGH confidence."
                    )

                recent = conn.execute("""
                    SELECT COUNT(*)
                    FROM restock_proposals
                    WHERE product_id = ?
                    AND status = 'APPLIED'
                    AND resolved_at >= datetime('now', '-1 day')
                """, (product_id,)).fetchone()[0]

                if recent:

                    raise ValueError(
                        "Product replenishment cooldown is active."
                    )

                usage = conn.execute("""
                    SELECT
                        COUNT(*) AS total_restocks,
                        COALESCE(SUM(proposed_quantity), 0) AS total_units

                    FROM restock_proposals

                    WHERE status = 'APPLIED'
                    AND resolved_by = ?
                    AND resolved_at >= datetime('now', '-1 day')

                """, (SYSTEM_INVENTORY_AGENT_ID,)).fetchone()

                if (
                    usage["total_restocks"]
                    >= MAX_AUTOMATIC_RESTOCKS_PER_DAY
                ):

                    raise ValueError(
                        "Daily automatic restocking limit reached."
                    )

                if (
                    usage["total_units"] + quantity
                    > MAX_AUTOMATIC_UNITS_PER_DAY
                ):

                    raise ValueError(
                        "Daily automatic replenishment unit limit reached."
                    )

            if new_quantity > 2147483647:
                raise ValueError("Stock limit exceeded.")

            cursor = conn.execute("""
                UPDATE inventory

                SET
                    stock_quantity = ?,
                    updated_at = CURRENT_TIMESTAMP

                WHERE product_id = ?
                  AND stock_quantity = ?
                  AND inventory_source = 'SIMULATED'

            """, (
                new_quantity,
                product_id,
                previous_quantity
            ))

            if cursor.rowcount != 1:
                raise ValueError(
                    "Inventory changed during restocking."
                )

            execution_type = (
                "AUTOMATIC" if automated else "ADMIN_APPROVED"
            )

            reason = (
                f"Restocking Agent proposal #{proposal_id}. "
                f"Execution: {execution_type}. "
                f"Simulated replenishment of {quantity} units. "
                f"Confidence: {forecast['confidence']}."
            )

            adjustment = conn.execute("""
                INSERT INTO inventory_adjustments (
                    product_id,
                    admin_id,
                    adjustment_type,
                    previous_quantity,
                    new_quantity,
                    quantity_change,
                    inventory_source,
                    reason
                )

                VALUES (
                    ?, ?, 'RESTOCK', ?, ?, ?,
                    'SIMULATED', ?
                )

            """, (
                product_id,
                admin_id,
                previous_quantity,
                new_quantity,
                quantity,
                reason
            ))

            cursor = conn.execute("""
                UPDATE restock_proposals

                SET
                    status = 'APPLIED',
                    resolved_at = CURRENT_TIMESTAMP,
                    resolved_by = ?

                WHERE proposal_id = ?
                  AND status = 'PENDING'

            """, (admin_id, proposal_id))

            if cursor.rowcount != 1:
                raise ValueError("Proposal status changed.")

            # Remove outdated forecast after stock changes.

            conn.execute("""
                DELETE FROM inventory_forecasts
                WHERE product_id = ?
            """, (product_id,))

            return {
                "proposal_id": proposal_id,
                "product_id": product_id,
                "product_name": item["product_name"],
                "adjustment_id": adjustment.lastrowid,
                "previous_quantity": previous_quantity,
                "quantity_added": quantity,
                "new_quantity": new_quantity,
                "inventory_source": "SIMULATED",
                "inventory_modified": True,
                "decision": "APPLIED"
            }


def reject_restock_proposal(proposal_id, admin_id):

    if (
    type(proposal_id) is not int
    or not 1 <= proposal_id <= 9223372036854775807
):
        raise ValueError("Invalid proposal ID.")

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_admin_account(conn, admin_id)

            cursor = conn.execute("""
                UPDATE restock_proposals

                SET
                    status = 'REJECTED',
                    resolved_at = CURRENT_TIMESTAMP,
                    resolved_by = ?

                WHERE proposal_id = ?
                  AND status = 'PENDING'

            """, (admin_id, proposal_id))

            if cursor.rowcount != 1:
                raise ValueError(
                    "Pending proposal not found."
                )

            return {
                "proposal_id": proposal_id,
                "decision": "REJECTED",
                "inventory_modified": False
            }