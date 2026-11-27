from uuid import uuid4

from app.services.agent_cart_service import (
    add_agent_selected_product
)
from app.tests.test_utils import create_test_customer

def test_idempotency():

    customer_id = create_test_customer()

    action_id = str(uuid4())

    print("\n===== FIRST REQUEST =====")

    first = add_agent_selected_product(
        customer_id=customer_id,
        product_id=1435155,
        product_name="DEMO Paracetamol 500 mg Tablet",
        quantity=2,
        action_id=action_id
    )

    print("CART ID:", first["cart_id"])
    print("QUANTITY ADDED:", first["quantity_added"])
    print("ALREADY PROCESSED:", first["already_processed"])

    print("\n===== DUPLICATE REQUEST =====")

    second = add_agent_selected_product(
        customer_id=customer_id,
        product_id=1435155,
        product_name="DEMO Paracetamol 500 mg Tablet",
        quantity=2,
        action_id=action_id
    )

    print("CART ID:", second["cart_id"])
    print("QUANTITY ADDED:", second["quantity_added"])
    print("ALREADY PROCESSED:", second["already_processed"])

    assert first["quantity_added"] == 2
    assert first["already_processed"] is False

    assert second["quantity_added"] == 0
    assert second["already_processed"] is True

    print("\nIDEMPOTENCY TEST PASSED")


if __name__ == "__main__":
    test_idempotency()