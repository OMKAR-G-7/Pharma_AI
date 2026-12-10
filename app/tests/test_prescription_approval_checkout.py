from contextlib import closing
from unittest.mock import patch

from app.database.db import get_connection
from app.tests.test_utils import create_test_customer

from app.services.cart_service import (
    create_cart,
    add_to_cart
)

from app.services.checkout_validation_service import (
    validate_checkout,
    validate_payment_eligibility
)

from app.services.prescription_submission_service import (
    get_applicable_prescription
)


PRODUCT_ID = 1435255


def mock_prescription_policy(product_id):

    if product_id == PRODUCT_ID:
        return {
            "product_id": product_id,
            "prescription_required": "TRUE",
            "message": "Prescription verification is required."
        }

    return {
        "product_id": product_id,
        "prescription_required": "UNKNOWN",
        "message": "Prescription policy has not been verified."
    }


def main():

    customer_id = create_test_customer()
    cart_id = create_cart(customer_id)

    add_to_cart(
        cart_id,
        PRODUCT_ID,
        1
    )

    with closing(get_connection()) as conn, conn:

        conn.execute("""
            INSERT INTO prescription_submissions (
                customer_id,
                product_id,
                cart_id,
                file_path,
                verification_status,
                valid_until,
                authorized_quantity,
                used_quantity
            )
            VALUES (?, ?, ?, ?, 'APPROVED', NULL, NULL, 0)
        """, (
            customer_id,
            PRODUCT_ID,
            cart_id,
            "TEST_ONLY_INCOMPLETE_PRESCRIPTION"
        ))

    prescription = get_applicable_prescription(
        customer_id=customer_id,
        product_id=PRODUCT_ID,
        cart_id=cart_id
    )

    assert prescription is not None

    assert prescription["verification_status"] == "APPROVED"

    print("PASS: Legacy approved prescription found")

    with patch(
        "app.services.checkout_validation_service.get_prescription_policy",
        side_effect=mock_prescription_policy
    ):

        result = validate_checkout(
            cart_id=cart_id,
            customer_id=customer_id
        )

        payment_result = validate_payment_eligibility(
            cart_id=cart_id,
            customer_id=customer_id
        )

    assert result["decision"] == "HOLD"

    item = next(
        item
        for item in result["items"]
        if item["product_id"] == PRODUCT_ID
    )

    assert item["prescription_status"] == "TRUE"

    print("\n===== VALIDATION DEBUG =====")
    print("CHECKOUT:", result)
    print("ITEM:", item)
    print("PAYMENT:", payment_result)
    print(
        "ACTUAL PRESCRIPTION STATUS:",
        item["prescription_verification_status"]
    )

    assert (
    item["prescription_verification_status"]
    == "INCOMPLETE_REVIEW"
)

    assert item["item_validation"] == "REVIEW_REQUIRED"

    print("PASS: Incomplete review detected")
    print("PASS: Checkout placed on hold")

    assert payment_result["payment_decision"] == "BLOCKED"

    print("PASS: Incomplete prescription blocks payment")



        # Verify incomplete authorization independently.

    with closing(get_connection()) as conn, conn:

        conn.execute("""
            UPDATE prescription_submissions
            SET reviewed_by = ?,
                reviewed_at = CURRENT_TIMESTAMP
            WHERE customer_id = ?
              AND product_id = ?
              AND cart_id = ?
        """, (
            "TEST_PHARMACIST",
            customer_id,
            PRODUCT_ID,
            cart_id
        ))

    with patch(
        "app.services.checkout_validation_service.get_prescription_policy",
        side_effect=mock_prescription_policy
    ):

        result = validate_checkout(
            cart_id=cart_id,
            customer_id=customer_id
        )

        payment_result = validate_payment_eligibility(
            cart_id=cart_id,
            customer_id=customer_id
        )

    item = next(
        item
        for item in result["items"]
        if item["product_id"] == PRODUCT_ID
    )

    assert (
        item["prescription_verification_status"]
        == "INCOMPLETE_AUTHORIZATION"
    ), item

    assert result["decision"] == "HOLD"

    assert payment_result["payment_decision"] == "BLOCKED"

    print("PASS: Incomplete authorization detected")
    print("PASS: Missing authorization blocks payment")

    print("\nALL PRESCRIPTION APPROVAL CHECKOUT TESTS PASSED")


if __name__ == "__main__":
    main()