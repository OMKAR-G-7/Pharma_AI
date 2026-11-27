from unittest.mock import patch

from app.agents.order_tracking_agent import (
    OrderTrackingAgent
)


def run_tests():

    agent = OrderTrackingAgent()

    order = {
        "order_id": 21,
        "order_status": "COMPLETED",
        "status_message": "Your order is complete.",
        "total_amount": 100.0,
        "payment_status": "SUCCESS",
        "created_at": "2026-11-27",
        "items": [
            {
                "product_name": "DEMO Medicine",
                "quantity": 2
            }
        ],
        "prescriptions": [],
        "refund": None,
        "invoice_available": True,
        "invoice_number": "PA-000021",
        "simulated_delivery": True,
        "payment_mode": "TEST"
    }

    module = "app.agents.order_tracking_agent"

    with patch(
        f"{module}.get_customer_tracking_orders"
    ) as list_orders:

        list_orders.return_value = {
            "total": 1,
            "orders": [order]
        }

        result = agent.process(
            "Show my orders",
            "CUSTOMER_1"
        )

        assert "Order #21" in result

        list_orders.assert_called_with(
            customer_id="CUSTOMER_1",
            limit=5,
            offset=0
        )

        print("PASS: Recent order retrieval")

        result = agent.process(
            "Where is my order?",
            "CUSTOMER_1"
        )

        assert "Completed" in result
        assert "₹100.00" in result

        print("PASS: Latest order tracking")

        assert "PA-000021" in result

        print("PASS: Invoice availability")

        assert "simulated" in result

        print("PASS: Simulated delivery disclosure")

        list_orders.return_value = {
            "total": 0,
            "orders": []
        }

        result = agent.process(
            "Show my orders",
            "CUSTOMER_1"
        )

        assert "not placed any orders" in result

        print("PASS: Empty order history")

        refund_order = {
            **order,
            "order_status": "REFUNDED",
            "invoice_available": False,
            "refund": {
                "refund_status": "PROCESSED",
                "amount": 10000
            }
        }

        list_orders.return_value = {
            "total": 1,
            "orders": [refund_order]
        }

        result = agent.process(
            "What is my refund status?",
            "CUSTOMER_1"
        )

        assert "Refund status: Processed" in result
        assert "Refund amount: ₹100.00" in result

        print("PASS: Refund status retrieval")

    with patch(
        f"{module}.get_customer_order_tracking"
    ) as get_order:

        get_order.return_value = order

        result = agent.process(
            "Track order 21",
            "CUSTOMER_1"
        )

        get_order.assert_called_once_with(
            customer_id="CUSTOMER_1",
            order_id=21
        )

        assert "Order #21" in result

        print("PASS: Specific order retrieval")

        get_order.side_effect = ValueError(
            "Order not found."
        )

        result = agent.process(
            "Track order 999999",
            "CUSTOMER_1"
        )

        assert "could not find" in result

        print("PASS: Inaccessible order handling")

    assert agent.process(
        "I want two Paracetamol tablets",
        "CUSTOMER_1"
    ) is None

    print("PASS: Medicine requests not intercepted")

    assert agent.process(
        "Cancel order 21",
        "CUSTOMER_1"
    ) is None

    print("PASS: Cancellation not treated as tracking")

    print("\nALL ORDER TRACKING AGENT TESTS PASSED")


if __name__ == "__main__":

    run_tests()