from app.tests.test_utils import create_test_customer

from uuid import uuid4

from app.agents.chat_agent import run_chat_agent


CUSTOMER_ID = create_test_customer()
CONVERSATION_ID = f"additional-test-{uuid4().hex}"

test_cases = [
    (
        "I want 1 DEMO Cetirizine 10 mg Tablet",
        "ADDED_TO_CART"
    ),
    (
        "I want Paracetamol",
        "SELECT_QUANTITY"
    ),
    (
        "two",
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
        "No thanks.",
        "ADDED_TO_CART"
    ),
    (
        "No.",
        "ASK_CHECKOUT"
    ),
    (
        "No thanks",
        None
    )
]


for message, expected_stage in test_cases:

    result = run_chat_agent(
        user_message=message,
        conversation_id=CONVERSATION_ID,
        customer_id=CUSTOMER_ID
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


print("\nALL ADDITIONAL MEDICINE TESTS PASSED")
