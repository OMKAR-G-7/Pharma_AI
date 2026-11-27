from app.services.cart_service import create_cart, add_to_cart
from app.services.checkout_validation_service import validate_checkout

CUSTOMER_ID = "PAT001"
PRODUCT_ID = 1204782

# Create fresh cart
cart_id = create_cart(
    CUSTOMER_ID,
    "Checkout Validation Test"
)

# Add medicine
add_to_cart(
    cart_id,
    PRODUCT_ID,
    2
)

# Validate checkout
result = validate_checkout(
    cart_id,
    CUSTOMER_ID
)

print("\nCHECKOUT VALIDATION RESULT")
print("==========================")

print(result)