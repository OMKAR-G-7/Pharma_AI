from app.tests.test_utils import create_test_customer

from uuid import uuid4

from app.agents.chat_agent import run_chat_agent
from app.services.cart_service import get_customer_carts, get_cart

CUSTOMER_ID = create_test_customer()
CONVERSATION_ID = f"cart-test:{uuid4()}"

messages = [
    "I want 2 paracetamol tablets",
    "500 mg",
    "2",
    "yes"
]

print("\n===== AGENT CART INTEGRATION TEST =====")

for message in messages:
    print(f"\nUSER: {message}")

    result = run_chat_agent(
        user_message=message,
        conversation_id=CONVERSATION_ID,
        customer_id=CUSTOMER_ID
    )

    print("AGENT:", result.get("response"))

    pending = result.get("pending_order")

    if pending:
        print("STAGE:", pending.get("stage"))

print("\n===== DATABASE CART VERIFICATION =====")

carts = get_customer_carts(CUSTOMER_ID)

active_carts = [
    cart for cart in carts
    if cart["status"] == "ACTIVE"
]

if not active_carts:
    raise AssertionError("No active cart found.")

cart_id = active_carts[0]["cart_id"]
cart = get_cart(cart_id)

print("CART ID:", cart_id)

for item in cart["items"]:
    print(
        item["product_id"],
        item["product_name"],
        "QUANTITY:",
        item["quantity"]
    )

assert any(
    item["product_id"] == 1435155
    and item["quantity"] == 2
    for item in cart["items"]
), "Incorrect medicine or quantity in the cart."

assert pending is not None
assert pending["stage"] == "ADDED_TO_CART"

print("\nAGENT CART INTEGRATION TEST PASSED")
