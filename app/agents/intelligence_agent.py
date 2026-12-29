from app.agents.refill_agent import refill_agent
from app.agents.reorder_agent import reorder_agent

from app.services.refill_reminder_service import (
    get_reminder_preferences,
    update_reminder_preferences,
    get_customer_reminders
)


class IntelligenceAgent:

    def process(
        self,
        message,
        customer_id,
        pending_stage=None,
        source="text"
    ):

        text = " ".join(
            message.casefold().strip().rstrip(".?!").split()
        )

        reorder_response = reorder_agent.process(
            text,
            customer_id
        )

        if reorder_response is not None:

            return reorder_response

        if text in {
            "show my refill predictions",
            "show refill predictions",
            "show my predicted refills",
            "when is my next refill"
        }:

            result = refill_agent.analyze_customer(
                customer_id
            )

            if not result["predictions"]:

                return (
                    "There is not enough purchase history "
                    "to estimate your next purchase yet.\n\n"
                    "At least three distinct purchase dates "
                    "for the same product are required."
                )

            lines = [
                "Your estimated repurchase dates:",
                ""
            ]

            for item in result["predictions"][:10]:

                lines.append(
                    f"- {item['product_name']}\n"
                    f"Estimated date: "
                    f"{item['predicted_refill_date']}\n"
                    f"Pattern confidence: "
                    f"{item['confidence_level']}\n"
                )

            lines.append(result["disclaimer"])

            return "\n".join(lines)

        if text in {
            "show my refill reminders",
            "show refill reminders",
            "show my reminders"
        }:

            preferences = get_reminder_preferences(
                customer_id
            )

            if not preferences["reminders_enabled"]:

                return (
                    "Your refill reminders are disabled.\n\n"
                    "Say 'enable refill reminders' "
                    "to enable them."
                )

            reminders = get_customer_reminders(
                customer_id
            )

            if not reminders:

                return (
                    "You have no available refill reminders."
                )

            lines = ["Your refill reminders:", ""]

            for item in reminders[:10]:

                lines.append(
                    f"- {item['product_name']}\n"
                    f"Estimated repurchase date: "
                    f"{item['predicted_refill_date']}\n"
                )

            lines.append(
                "These are purchase-pattern reminders, "
                "not instructions to take medicine."
            )

            return "\n".join(lines)

        if text in {
            "enable refill reminders",
            "disable refill reminders"
        }:

            if pending_stage:

                return (
                    "Please complete or cancel your "
                    "pending request before changing "
                    "your reminder preferences."
                )

            if source == "voice":

                return (
                    "Please use your dashboard or type "
                    "the reminder preference command "
                    "to confirm this change."
                )

            enabled = text == "enable refill reminders"

            preferences = get_reminder_preferences(
                customer_id
            )

            update_reminder_preferences(
                customer_id=customer_id,
                enabled=enabled,
                days_before=preferences[
                    "reminder_days_before"
                ]
            )

            if enabled:

                return (
                    "Your in-app refill reminders "
                    "have been enabled.\n\n"
                    "Reminders depend on sufficient "
                    "purchase history and consistent "
                    "purchase intervals."
                )

            return (
                "Your refill reminders have been disabled."
            )

        return None


intelligence_agent = IntelligenceAgent()