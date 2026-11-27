from app.tests.test_utils import create_test_customer

from uuid import uuid4

from app.agents.chat_agent import run_chat_agent

CUSTOMER_ID = create_test_customer()
CONVERSATION_ID = f"continuation-test:{uuid4()}"

messages = [
    "I want 2 paracetamol tablets",
    "500 mg",
    "2",
    "yes",
    "no",
    "yes"
]

for message in messages:

    result = run_chat_agent(
        user_message=message,
        conversation_id=CONVERSATION_ID,
        customer_id=CUSTOMER_ID
    )

    pending = result.get("pending_order")

    print("\nUSER:", message)
    print("AGENT:", result.get("response"))
    print(
        "STAGE:",
        pending.get("stage") if pending else None
    )

assert pending is not None
assert pending["stage"] in {
    "CHECKOUT_VALIDATED",
    "CHECKOUT_ON_HOLD"
}

print("\nCHAT CONTINUATION TEST PASSED")
