from app.services.payment_init_audit_service import (
    start_payment_audit,
    update_payment_audit,
    get_payment_audit
)


def run_tests():

    # Use an existing order from your development database.
    # This test only creates an audit record, not a payment.
    from app.database.db import get_connection

    conn = get_connection()

    try:
        row = conn.execute(
            """
            SELECT order_id, customer_id
            FROM orders
            ORDER BY order_id DESC
            LIMIT 1
            """
        ).fetchone()

        assert row is not None, "No order found for audit test."

        order_id = row[0]
        customer_id = row[1]

    finally:
        conn.close()

    audit_id = start_payment_audit(order_id, customer_id)

    audit = get_payment_audit(audit_id, customer_id)

    assert audit is not None
    assert audit["status"] == "INITIATED"

    print("PASS: Payment audit started")

    update_payment_audit(
        audit_id=audit_id,
        customer_id=customer_id,
        status="EXTERNAL_CREATED",
        razorpay_order_id="TEST_RAZORPAY_ORDER"
    )

    audit = get_payment_audit(audit_id, customer_id)

    assert audit["status"] == "EXTERNAL_CREATED"
    assert audit["razorpay_order_id"] == "TEST_RAZORPAY_ORDER"

    print("PASS: External Razorpay order recorded")

    update_payment_audit(
        audit_id=audit_id,
        customer_id=customer_id,
        status="LOCAL_SAVED"
    )

    audit = get_payment_audit(audit_id, customer_id)

    assert audit["status"] == "LOCAL_SAVED"

    print("PASS: Local payment record saved")

    assert get_payment_audit(audit_id, "WRONG_CUSTOMER") is None

    print("PASS: Cross-customer audit access blocked")

    print("\nPAYMENT INIT AUDIT SERVICE TEST PASSED")


if __name__ == "__main__":
    run_tests()