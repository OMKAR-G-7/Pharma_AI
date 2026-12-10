from uuid import uuid4

from app.agents.chat_agent import run_chat_agent
from app.tests.test_utils import create_test_customer
from app.services.cart_service import (
    get_customer_carts,
    get_cart
)


def test_chat_memory():

    conversation_id = f"test-memory-{uuid4().hex}"
    customer_id = create_test_customer()

    test_cases = [
        (
            "I want 2 paracetamol tablets",
            "SELECT_STRENGTH"
        ),
        (
            "500 mg",
            "SELECT_PRODUCT"
        ),
        (
            "2",
            "CONFIRM_PRODUCT"
        ),
        (
            "yes",
            "ADDED_TO_CART"
        )
    ]

    for message, expected_stage in test_cases:

        result = run_chat_agent(
            user_message=message,
            conversation_id=conversation_id,
            customer_id=customer_id
        )

        pending = result.get("pending_order")

        stage = pending.get("stage") if pending else None

        print("\nUSER:", message)
        print("AGENT:", result.get("response"))
        print("STAGE:", stage)

        assert stage == expected_stage, (
            f"Expected {expected_stage}, got {stage}"
        )

        print("PASS")

    carts = get_customer_carts(customer_id)

    active_carts = [
        cart for cart in carts
        if cart["status"] == "ACTIVE"
    ]

    assert len(active_carts) == 1

    cart = get_cart(active_carts[0]["cart_id"])

    assert any(
        item["product_id"] == 1435155
        and item["quantity"] == 2
        for item in cart["items"]
    ), "Incorrect medicine or quantity in cart."

    print("\nALL CHAT MEMORY TESTS PASSED")


if __name__ == "__main__":
    test_chat_memory()