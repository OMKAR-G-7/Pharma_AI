from contextlib import closing

from app.database.db import get_connection

from app.services.customer_purchase_service import (
    get_grouped_purchase_history
)

from app.services.refill_prediction_service import (
    predict_refill
)


def get_reorder_recommendations(customer_id, limit=10):

    limit = max(1, min(int(limit), 50))

    recommendations = []

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        history = get_grouped_purchase_history(
            customer_id,
            connection=conn
        )

        for product in history:

            inventory = conn.execute("""
                SELECT
                    m.product_id,
                    m.product_name,
                    m.price_inr,
                    m.price_source,
                    i.stock_quantity,
                    i.inventory_source,
                    pp.prescription_required

                FROM medicines m

                LEFT JOIN inventory i
                    ON i.product_id = m.product_id

                LEFT JOIN prescription_policies pp
                    ON pp.product_id = m.product_id

                WHERE m.product_id = ?

                  AND m.is_active = 1

            """, (product["product_id"],)).fetchone()

            if inventory is None:
                continue

            prediction = predict_refill(
                product["purchase_dates"]
            )

            recommendations.append({
                "product_id": product["product_id"],

                "product_name": product["product_name"],

                "purchase_count": product["purchase_count"],

                "last_purchase_date":
                    product["last_purchase_date"],

                "previous_quantity":
                    product["last_quantity"],

                "price_inr": inventory["price_inr"],

                "price_source": inventory["price_source"],

                "stock_quantity":
                    inventory["stock_quantity"],

                "inventory_source":
                    inventory["inventory_source"] or "UNKNOWN",

                "prescription_required": (
                    inventory["prescription_required"]
                    if inventory["prescription_required"] is not None
                    else "UNKNOWN"
                ),

                "refill_prediction": prediction,

                "recommendation_reason": (
                    "Previously purchased product. "
                    "Available for customer-initiated review."
                ),

                "requires_customer_confirmation": True
            })

    recommendations.sort(
        key=lambda item: (
            item["purchase_count"],
            item["last_purchase_date"],
            item["product_id"]
        ),
        reverse=True
    )

    return {
        "total": len(recommendations),

        "recommendations": recommendations[:limit],

        "disclaimer": (
            "Based on previous purchases, not medical need. "
            "All new orders require normal inventory, "
            "prescription and checkout validation."
        )
    }