from app.tests.test_utils import create_test_customer

from uuid import uuid4

from app.agents.chat_agent import run_chat_agent


CUSTOMER_ID = create_test_customer()
CONVERSATION_ID = f"quantity-test-{uuid4().hex}"


test_cases = [
    ("I want Paracetamol", "SELECT_QUANTITY"),
    ("0", "SELECT_QUANTITY"),
    ("-2", "SELECT_QUANTITY"),
    ("two", "SELECT_STRENGTH"),
    ("500 mg", "SELECT_PRODUCT"),
    ("2", "CONFIRM_PRODUCT")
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


# Test product cancellation separately

result = run_chat_agent(
    user_message="No.",
    conversation_id=CONVERSATION_ID,
    customer_id=CUSTOMER_ID
)

pending = result.get("pending_order")
stage = pending.get("stage") if pending else None

print("\nUSER: No.")
print("AGENT:", result.get("response"))
print("STAGE:", stage)

assert stage in {None, "ADDED_TO_CART"}

print("PASS: Product selection cancelled")

print("\nALL QUANTITY CONTINUATION TESTS PASSED")
