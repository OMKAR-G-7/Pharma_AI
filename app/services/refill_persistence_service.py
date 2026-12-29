from contextlib import closing

from app.database.db import get_connection

from app.agents.refill_agent import refill_agent

from app.services.agent_monitor import monitor_agent

@monitor_agent(
    "RefillAgent",
    "PREDICT_REFILL"
)
def refresh_customer_predictions(customer_id):

    with closing(get_connection()) as conn:

        conn.execute("PRAGMA foreign_keys = ON")

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            customer = conn.execute("""
                SELECT customer_id
                FROM customers
                WHERE customer_id = ?
                  AND role = 'CUSTOMER'
            """, (customer_id,)).fetchone()

            if customer is None:
                raise ValueError("Invalid customer.")

            result = refill_agent.analyze_customer(
                customer_id,
                connection=conn
            )

            active_keys = {
                (
                    item["product_id"],
                    item["last_purchase_date"]
                )
                for item in result["predictions"]
            }

            existing = conn.execute("""
                SELECT
                    prediction_id,
                    product_id,
                    last_purchase_date

                FROM refill_predictions

                WHERE customer_id = ?
                  AND data_source = 'VERIFIED_ORDERS'
                  AND prediction_status = 'ACTIVE'
            """, (customer_id,)).fetchall()

            superseded = 0
            changed = 0

            for row in existing:

                key = (
                    row["product_id"],
                    row["last_purchase_date"]
                )

                if key not in active_keys:

                    conn.execute("""
                        UPDATE refill_predictions

                        SET prediction_status = 'SUPERSEDED',
                            updated_at = CURRENT_TIMESTAMP

                        WHERE prediction_id = ?
                    """, (row["prediction_id"],))

                    conn.execute("""
                        UPDATE refill_reminders

                        SET reminder_status = 'CANCELLED',
                            updated_at = CURRENT_TIMESTAMP

                        WHERE prediction_id = ?
                          AND reminder_status IN (
                              'PENDING',
                              'AVAILABLE'
                          )
                    """, (row["prediction_id"],))

                    superseded += 1

            for item in result["predictions"]:

                cursor = conn.execute("""
                    INSERT INTO refill_predictions (
                        customer_id,
                        product_id,
                        last_purchase_date,
                        predicted_refill_date,
                        average_interval_days,
                        observation_count,
                        confidence_level,
                        prediction_method,
                        data_source
                    )

                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?,
                        'VERIFIED_ORDERS'
                    )

                    ON CONFLICT (
                        customer_id,
                        product_id,
                        last_purchase_date,
                        data_source
                    )

                    DO UPDATE SET
    predicted_refill_date =
        excluded.predicted_refill_date,

    average_interval_days =
        excluded.average_interval_days,

    observation_count =
        excluded.observation_count,

    confidence_level =
        excluded.confidence_level,

    prediction_method =
        excluded.prediction_method,

    prediction_status = 'ACTIVE',

    updated_at = CURRENT_TIMESTAMP

WHERE refill_predictions.prediction_status = 'SUPERSEDED'
                """, (
                    customer_id,
                    item["product_id"],
                    item["last_purchase_date"],
                    item["predicted_refill_date"],
                    item["average_interval_days"],
                    item["observation_count"],
                    item["confidence_level"],
                    item["prediction_method"]
                ))

                changed += cursor.rowcount

                conn.execute("""
                    UPDATE refill_predictions

                    SET predicted_refill_date = ?,
                        average_interval_days = ?,
                        observation_count = ?,
                        confidence_level = ?,
                        prediction_method = ?,
                        updated_at = CURRENT_TIMESTAMP

                    WHERE customer_id = ?
                      AND product_id = ?
                      AND last_purchase_date = ?
                      AND data_source = 'VERIFIED_ORDERS'
                      AND prediction_status = 'ACTIVE'
                """, (
                    item["predicted_refill_date"],
                    item["average_interval_days"],
                    item["observation_count"],
                    item["confidence_level"],
                    item["prediction_method"],
                    customer_id,
                    item["product_id"],
                    item["last_purchase_date"]
                ))

            return {
                "decision": result["decision"],
                "products_analyzed":
                    result["products_analyzed"],
                "predictions_generated":
                    result["prediction_count"],
                "predictions_inserted_or_reactivated": changed,
                "predictions_superseded": superseded
            }


def get_saved_predictions(customer_id):

    with closing(get_connection()) as conn:

        rows = conn.execute("""
            SELECT
                rp.*,
                m.product_name

            FROM refill_predictions rp

            JOIN medicines m
                ON m.product_id = rp.product_id

            WHERE rp.customer_id = ?
              AND rp.prediction_status = 'ACTIVE'
              AND rp.data_source = 'VERIFIED_ORDERS'
              AND m.is_active = 1

            ORDER BY rp.predicted_refill_date
        """, (customer_id,)).fetchall()

        return [dict(row) for row in rows]