from contextlib import closing

from app.database.db import get_connection
from app.config import INVENTORY_MODE

from app.services.restocking_service import (
    get_restock_proposals
)


def get_inventory_intelligence():

    with closing(get_connection()) as conn:

        rows = conn.execute("""
            SELECT
                f.*,
                m.product_name,
                i.stock_quantity AS live_stock,

                CASE
                    WHEN i.stock_quantity IS NULL
                        OR i.stock_quantity != f.current_stock
                        OR i.inventory_source IS NULL
                        OR i.inventory_source != f.inventory_source
                        OR f.updated_at <
                            datetime('now', '-15 minutes')
                    THEN 1
                    ELSE 0
                END AS is_stale

            FROM inventory_forecasts f

            JOIN medicines m
                ON m.product_id = f.product_id

            LEFT JOIN inventory i
                ON i.product_id = f.product_id

            WHERE m.is_active = 1

            ORDER BY

                f.requires_review DESC,

                CASE f.forecast_status
                    WHEN 'OUT_OF_STOCK' THEN 1
                    WHEN 'RESTOCK_REQUIRED' THEN 2
                    WHEN 'MONITOR' THEN 3
                    WHEN 'INSUFFICIENT_DATA' THEN 4
                    ELSE 5
                END,

                f.current_stock ASC,

                m.product_name

        """).fetchall()

        forecasts = [dict(row) for row in rows]

        pending_count = conn.execute("""
            SELECT COUNT(*)
            FROM restock_proposals
            WHERE status = 'PENDING'
        """).fetchone()[0]

    proposals = get_restock_proposals("ALL")

    return {
        "inventory_mode": INVENTORY_MODE,

        "summary": {

            "products_analyzed": len(forecasts),

            "review_required": sum(
                item["requires_review"]
                for item in forecasts
            ),

            "insufficient_data": sum(
                item["forecast_status"] == "INSUFFICIENT_DATA"
                for item in forecasts
            ),

            "restock_required": sum(
                item["forecast_status"] in {
                    "OUT_OF_STOCK",
                    "RESTOCK_REQUIRED"
                }
                for item in forecasts
            ),

            "stale_forecasts": sum(
                item["is_stale"]
                for item in forecasts
            ),

            "pending_proposals": pending_count
        },

        "forecasts": forecasts,

        "proposals": proposals,

        "disclaimer": (
            "Forecasts are historical demand estimates. "
            "Confidence is heuristic. "
            "Restocking is restricted to simulated inventory."
        )
    }