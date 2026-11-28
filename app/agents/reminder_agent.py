import logging

from contextlib import closing

from app.database.db import get_connection

from app.services.refill_persistence_service import (
    refresh_customer_predictions
)

from app.services.refill_reminder_service import (
    schedule_customer_reminders,
    activate_due_reminders
)

from app.services.agent_monitor import monitor_agent


logger = logging.getLogger(__name__)


class ReminderAgent:

    @monitor_agent(
        "ReminderAgent",
        "RUN_CYCLE"
    )
    def run_cycle(self):

        with closing(get_connection()) as conn:

            customers = conn.execute("""
                SELECT pref.customer_id

                FROM refill_preferences pref

                JOIN customers c
                    ON c.customer_id = pref.customer_id

                WHERE pref.reminders_enabled = 1
                  AND c.role = 'CUSTOMER'
            """).fetchall()

        results = {
            "customers_analyzed": 0,
            "predictions_generated": 0,
            "predictions_inserted_or_reactivated": 0,
            "reminders_scheduled": 0,
            "reminders_activated": 0,
            "errors": 0
        }

        for customer in customers:

            customer_id = customer["customer_id"]

            try:

                prediction = refresh_customer_predictions(
                    customer_id
                )

                results["customers_analyzed"] += 1

                results["predictions_generated"] += (
                    prediction["predictions_generated"]
                )

                results["predictions_inserted_or_reactivated"] += (
                    prediction["predictions_inserted_or_reactivated"]
                )

                results["reminders_scheduled"] += (
                    schedule_customer_reminders(
                        customer_id
                    )
                )

                results["reminders_activated"] += (
                    activate_due_reminders(
                        customer_id
                    )
                )

            except Exception as error:

                results["errors"] += 1

                logger.error(
                    "Reminder analysis failed: %s",
                    type(error).__name__
                )


        results["decision"] = (
            "COMPLETED_WITH_ERRORS"
            if results["errors"] > 0
            else "COMPLETED"
        )

        return results


reminder_agent = ReminderAgent()