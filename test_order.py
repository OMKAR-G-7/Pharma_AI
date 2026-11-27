from app.services.order_service import (
    create_order_from_cart,
    get_order
)

CUSTOMER_ID = "PAT001"

# Replace with an existing ACTIVE cart ID
CART_ID = 1

try:

    order = create_order_from_cart(
        CART_ID,
        CUSTOMER_ID
    )

    print("\nORDER CREATED")
    print("================")

    print(order)

    print("\nFETCHING ORDER")

    saved_order = get_order(order["order_id"])

    print(saved_order)

except ValueError as error:

    print("ERROR:", error)