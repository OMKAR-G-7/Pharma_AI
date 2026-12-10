from app.tests.test_utils import create_test_customer

from app.agents.chat_agent import run_chat_agent
from uuid import uuid4

test_messages = [
    "I want 2 DEMO Paracetamol 500 mg Tablet",
    "I want 2 DEMO Paracetamol 500 mg Tablet and 3 DEMO Cetirizine 10 mg Tablet",
    "I want Paracetamol",
    "I want 2 UnknownMedicine123"
]

for message in test_messages:

    print("\nUSER:", message)

    result = run_chat_agent(
    user_message=message,
    conversation_id=f"test-inventory-{uuid4().hex}",
    customer_id=create_test_customer()
)

    print("INTENT:", result["intent"])
    print("EXTRACTED ORDER:", result["extracted_order"])
    print("INVENTORY:", result.get("inventory_result"))
    print("RESPONSE:", result["response"])
