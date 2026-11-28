from app.services.personalized_reorder_service import (
    get_reorder_recommendations
)

from app.services.agent_monitor import monitor_agent


class ReorderAgent:

    COMMANDS = frozenset({
        "show my previous medicines",
        "show my previous purchases",
        "show my purchase history",
        "show my reorder suggestions",
        "show reorder suggestions",
        "what have i ordered before",
        "show my frequently purchased medicines",
        "show my reorder recommendations"
    })

    def matches(self, message):

        normalized = " ".join(
            message.casefold().strip().rstrip(".?!").split()
        )

        return normalized in self.COMMANDS

    @monitor_agent(
        "ReorderAgent",
        "GENERATE_RECOMMENDATIONS"
    )
    def analyze_customer(self, customer_id):

        return get_reorder_recommendations(
            customer_id=customer_id
        )

    def build_response(self, recommendations):

        if not recommendations:

            return (
                "I couldn't find any eligible completed "
                "purchases in your account yet."
            )

        lines = [
            "Here are products from your previous purchases:",
            ""
        ]

        for index, item in enumerate(
            recommendations,
            start=1
        ):

            lines.append(
                f"{index}. {item['product_name']}\n"
                f"Previously purchased: "
                f"{item['purchase_count']} order(s)\n"
                f"Last purchase: "
                f"{item['last_purchase_date']}\n"
                f"Previous quantity: "
                f"{item['previous_quantity']}\n"
            )

        lines.append(
            "To select a product, say "
            "'reorder the first one' or 'reorder 1'. "
            "I will then ask for the quantity."
        )

        lines.append(
            "Previous purchases do not establish "
            "your current medical needs."
        )

        return "\n".join(lines)

    def process(self, message, customer_id):

        if not self.matches(message):
            return None

        result = self.analyze_customer(customer_id)

        return self.build_response(
            result["recommendations"]
        )


reorder_agent = ReorderAgent()