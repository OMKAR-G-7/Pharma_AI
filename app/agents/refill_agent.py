from app.services.customer_purchase_service import (
    get_grouped_purchase_history
)

from app.services.refill_prediction_service import (
    predict_refill
)

from app.services.agent_monitor import monitor_agent

class RefillAgent:

    @monitor_agent(
        "RefillAgent",
        "PREDICT_REFILL"
    )
    def analyze_customer(self, customer_id, connection=None):

        history = get_grouped_purchase_history(
            customer_id,
            connection=connection
        )

        predictions = []

        insufficient_data = []

        for product in history:

            result = predict_refill(
                product["purchase_dates"]
            )

            record = {
                "product_id": product["product_id"],
                "product_name": product["product_name"],
                **result
            }

            if result["status"] == "PREDICTED":

                predictions.append(record)

            else:

                insufficient_data.append(record)

        predictions.sort(
            key=lambda item: item["predicted_refill_date"]
        )

        return {
            "decision": (
                "PREDICTIONS_AVAILABLE"
                if predictions
                else "INSUFFICIENT_DATA"
            ),

            "products_analyzed": len(history),

            "prediction_count": len(predictions),

            "predictions": predictions,

            "insufficient_data": insufficient_data,

            "data_source": "VERIFIED_ORDERS",

            "disclaimer": (
                "Predictions estimate purchasing patterns, "
                "not medication schedules or treatment needs."
            )
        }


refill_agent = RefillAgent()