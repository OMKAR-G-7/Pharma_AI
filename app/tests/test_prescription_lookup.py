from app.services.prescription_submission_service import (
    get_applicable_prescription
)

CUSTOMER_ID = "PATb07d51f032614ac6"
CART_ID = 13

PRODUCT_IDS = [
    202796,
    1435155
]

print("\n===== PRESCRIPTION LOOKUP TEST =====")

for product_id in PRODUCT_IDS:

    result = get_applicable_prescription(
        customer_id=CUSTOMER_ID,
        product_id=product_id,
        cart_id=CART_ID
    )

    print(f"\nPRODUCT ID: {product_id}")

    if result:
        print("SUBMISSION ID:", result["submission_id"])
        print("STATUS:", result["verification_status"])
        print("CART ID:", result["cart_id"])
    else:
        print("NO APPLICABLE PRESCRIPTION FOUND")

print("\nPRESCRIPTION LOOKUP TEST COMPLETED")