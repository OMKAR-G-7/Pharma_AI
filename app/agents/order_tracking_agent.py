import re

from app.services.order_tracking_service import (
    get_customer_order_tracking,
    get_customer_tracking_orders
)


class OrderTrackingAgent:

    LIST_COMMANDS = {
        "show my orders",
        "my orders",
        "view my orders",
        "list my orders",
        "show order history",
        "show my order history",
        "order history",
        "track my orders"
    }

    LATEST_COMMANDS = {
        "where is my order",
        "track my order",
        "show my order",
        "show my latest order",
        "latest order",
        "order status",
        "my order status",
        "check my order status",
        "has my order been delivered",
        "is my order delivered",
        "when will my order arrive",
        "show my invoice",
        "show my payment status",
        "what is my payment status",
        "show my prescription status"
    }

    REFUND_COMMANDS = {
        "show my refund",
        "refund status",
        "my refund status",
        "check my refund status",
        "what is my refund status",
        "where is my refund",
        "has my refund been processed"
    }

    @staticmethod
    def normalize(message):

        return re.sub(
            r"\s+",
            " ",
            message.casefold()
        ).strip().rstrip(".?!।॥").strip()

    @staticmethod
    def format_status(status):

        return str(status).replace(
            "_", " "
        ).title()

    def format_order(self, order):

        lines = [
            f"Order #{order['order_id']}",
            "",
            "Status: "
            + self.format_status(order["order_status"]),
            order["status_message"],
            "",
            f"Order total: ₹{order['total_amount']:.2f}",
            "Payment status: "
            + self.format_status(order["payment_status"]),
            f"Placed on: {order['created_at']}",
            "",
            "Medicines:"
        ]

        for item in order["items"]:

            lines.append(
                f"- {item['product_name']}: "
                f"{item['quantity']}"
            )

        if order["prescriptions"]:

            lines.append("\nPrescription review:")

            for prescription in order["prescriptions"]:

                lines.append(
                    f"- {prescription['product_name']}: "
                    + self.format_status(
                        prescription["verification_status"]
                    )
                )

        refund = order.get("refund")

        if refund:

            lines.extend([
                "",
                "Refund status: "
                + self.format_status(
                    refund["refund_status"]
                ),
                f"Refund amount: ₹{refund['amount'] / 100:.2f}"
            ])

        if order.get("invoice_available"):

            lines.extend([
                "",
                f"Invoice: {order['invoice_number']}",
                "Your invoice is available "
                "on the My Orders page."
            ])

        if order.get("simulated_delivery"):

            lines.append(
                "\nDelivery tracking is simulated "
                "for this demonstration order."
            )

        if order.get("payment_mode") == "TEST":

            lines.append(
                "Payment environment: Test mode."
            )

        return "\n".join(lines)



    def confirm_payment(self, customer_id, order_id):

        order = get_customer_order_tracking(
            customer_id=customer_id,
            order_id=order_id
        )

        if order["payment_status"] != "SUCCESS":
            raise ValueError(
                "Payment has not been successfully verified."
            )

        if order.get("refund"):
            raise ValueError(
                "This order has a refund record. "
                "Please check your order status."
            )

        return (
            "Your payment has been verified successfully!\n\n"
            + self.format_order(order)
            + "\n\nYou can ask me to track your order "
            "or continue shopping."
        )


    def show_orders(self, customer_id):

        result = get_customer_tracking_orders(
            customer_id=customer_id,
            limit=5,
            offset=0
        )

        orders = result["orders"]

        if not orders:

            return "You have not placed any orders yet."

        lines = [
            f"Your recent orders ({result['total']} total):",
            ""
        ]

        for order in orders:

            lines.extend([
                f"Order #{order['order_id']}",
                "Status: "
                + self.format_status(
                    order["order_status"]
                ),
                f"Total: ₹{order['total_amount']:.2f}",
                ""
            ])

        lines.append(
            "Say 'Track order' followed by the order "
            "number to view its details."
        )

        return "\n".join(lines)

    def show_latest_order(self, customer_id):

        result = get_customer_tracking_orders(
            customer_id=customer_id,
            limit=1,
            offset=0
        )

        if not result["orders"]:

            return "You have not placed any orders yet."

        return self.format_order(
            result["orders"][0]
        )

    def show_order(self, customer_id, order_id):

        try:

            order = get_customer_order_tracking(
                customer_id=customer_id,
                order_id=order_id
            )

        except ValueError:

            return (
                "I could not find that order "
                "in your account."
            )

        return self.format_order(order)

    def show_refund(self, customer_id):

        result = get_customer_tracking_orders(
            customer_id=customer_id,
            limit=20,
            offset=0
        )

        for order in result["orders"]:

            if order.get("refund"):

                return self.format_order(order)

        return (
            "I could not find a refund "
            "among your recent orders."
        )

    def process(self, message, customer_id):

        text = self.normalize(message)

        if text in self.LIST_COMMANDS:

            return self.show_orders(customer_id)

        if text in self.LATEST_COMMANDS:

            return self.show_latest_order(customer_id)

        if text in self.REFUND_COMMANDS:

            return self.show_refund(customer_id)

        match = re.fullmatch(
            r"(?:track|show|view|check|status of)"
            r"\s+(?:my\s+)?order\s*#?\s*"
            r"([1-9]\d{0,17})",
            text
        )

        if match:

            return self.show_order(
                customer_id,
                int(match.group(1))
            )

        return None