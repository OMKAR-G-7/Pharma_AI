from app.tests.test_utils import create_test_customer

from app.services.agent_cart_service import (
    add_agent_selected_product
)

from app.services.cart_service import get_cart
from uuid import uuid4


def test_agent_cart():

    customer_id = create_test_customer()

    result = add_agent_selected_product(
    customer_id=customer_id,
    product_id=1435155,
    product_name="DEMO Paracetamol 500 mg Tablet",
    quantity=2,
    action_id=str(uuid4())
)

    print("\n===== AGENT CART RESULT =====")
    print("CART ID:", result["cart_id"])
    print("PRODUCT ID:", result["product_id"])
    print("PRODUCT:", result["product_name"])
    print("QUANTITY ADDED:", result["quantity_added"])

    print("\n===== UPDATED CART =====")
    print(get_cart(result["cart_id"]))


if __name__ == "__main__":
    test_agent_cart()
