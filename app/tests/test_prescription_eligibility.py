from app.services.prescription_eligibility_service import (
    check_prescription_eligibility
)

CUSTOMER_ID = "PATb07d51f032614ac6"
CART_ID = 13
PRODUCT_ID = 202796

result = check_prescription_eligibility(
    customer_id=CUSTOMER_ID,
    product_id=PRODUCT_ID,
    cart_id=CART_ID,
    requested_quantity=1
)

print("\n===== PRESCRIPTION ELIGIBILITY TEST =====")
print("RESULT:", result)

assert result["eligible"] is False
assert result["status"] == "INCOMPLETE_AUTHORIZATION"

print("\nPRESCRIPTION ELIGIBILITY TEST PASSED")