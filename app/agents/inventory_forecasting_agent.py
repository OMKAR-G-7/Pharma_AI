from contextlib import closing

from app.database.db import get_connection

from app.services.inventory_demand_service import (
    get_inventory_demand
)

from app.services.inventory_forecasting_service import (
    forecast_inventory
)

from app.services.agent_monitor import monitor_agent


class InventoryForecastingAgent:

    def analyze_inventory(self, conn):

        demand = get_inventory_demand(conn)

        products = conn.execute("""
            SELECT
                m.product_id,
                m.product_name,
                i.stock_quantity,
                i.inventory_source

            FROM medicines m

            JOIN inventory i
                ON i.product_id = m.product_id

            WHERE m.is_active = 1

              AND i.stock_quantity >= 0

              AND i.inventory_source IN (
                  'REAL', 'SIMULATED'
              )

            ORDER BY m.product_id
        """).fetchall()

        forecasts = []

        for product in products:

            product_id = product["product_id"]

            prediction = forecast_inventory(
                current_stock=product["stock_quantity"],
                daily_demand=demand.get(product_id, [])
            )

            forecasts.append({

                "product_id": product_id,

                "product_name": product["product_name"],

                "inventory_source":
                    product["inventory_source"],

                "data_source": "VERIFIED_COMPLETED_ORDERS",

                **prediction
            })

        return forecasts

    @monitor_agent(
        "InventoryForecastingAgent",
        "FORECAST_INVENTORY"
    )
    def run_cycle(self):

        with closing(get_connection()) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                forecasts = self.analyze_inventory(conn)

                conn.execute(
                    "DELETE FROM inventory_forecasts"
                )

                for item in forecasts:

                    conn.execute("""
                        INSERT INTO inventory_forecasts (

                            product_id,
                            current_stock,
                            inventory_source,
                            forecast_status,
                            confidence,
                            observation_days,
                            demand_days,
                            average_daily_demand,
                            forecast_demand,
                            estimated_days_remaining,
                            reorder_point,
                            suggested_restock_quantity,
                            requires_review,
                            data_source

                        )

                        VALUES (
                            ?, ?, ?, ?, ?, ?, ?,
                            ?, ?, ?, ?, ?, ?, ?
                        )

                    """, (

                        item["product_id"],
                        item["current_stock"],
                        item["inventory_source"],
                        item["status"],
                        item["confidence"],
                        item.get("observation_days", 0),
                        item.get("demand_days", 0),
                        item["average_daily_demand"],
                        item["forecast_demand"],
                        item["estimated_days_remaining"],
                        item["reorder_point"],
                        item["suggested_restock_quantity"],
                        int(item["requires_review"]),
                        item["data_source"]
                    ))

        distribution = {}

        for item in forecasts:

            status = item["status"]

            distribution[status] = (
                distribution.get(status, 0) + 1
            )

        return {

            "agent": "InventoryForecastingAgent",

            "decision": "COMPLETED",

            "products_analyzed": len(forecasts),

            "status_distribution": distribution,

            "review_required": sum(
                item["requires_review"]
                for item in forecasts
            ),

            "insufficient_data": sum(
                item["status"] == "INSUFFICIENT_DATA"
                for item in forecasts
            ),

            "forecasts": forecasts
        }




inventory_forecasting_agent = InventoryForecastingAgent()