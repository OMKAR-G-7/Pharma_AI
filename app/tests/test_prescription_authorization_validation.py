from datetime import date, timedelta

from app.database.db import get_connection

from app.services.prescription_submission_service import (
    review_prescription
)


with get_connection() as conn:

    pharmacist = conn.execute("""
        SELECT customer_id
        FROM customers
        WHERE role = 'PHARMACIST'
        LIMIT 1
    """).fetchone()

assert pharmacist is not None

PHARMACIST_ID = pharmacist["customer_id"]


def expect_rejection(test_name, **kwargs):

    try:
        review_prescription(
            submission_id=1,
            reviewer_id=PHARMACIST_ID,
            decision="APPROVED",
            review_notes="Authorization validation test.",
            **kwargs
        )

    except ValueError as error:
        print(f"PASS: {test_name}")
        print("Reason:", error)

    else:
        raise AssertionError(
            f"FAIL: {test_name} was accepted."
        )


print("\n===== PRESCRIPTION AUTHORIZATION TEST =====")

expect_rejection(
    "Missing expiry",
    authorized_quantity=10
)

expect_rejection(
    "Missing quantity",
    valid_until="2027-12-31"
)

expect_rejection(
    "Expired prescription",
    valid_until=(
        date.today() - timedelta(days=1)
    ).isoformat(),
    authorized_quantity=10
)

expect_rejection(
    "Zero quantity",
    valid_until="2027-12-31",
    authorized_quantity=0
)

expect_rejection(
    "Negative quantity",
    valid_until="2027-12-31",
    authorized_quantity=-5
)

print("\nPRESCRIPTION AUTHORIZATION VALIDATION PASSED")