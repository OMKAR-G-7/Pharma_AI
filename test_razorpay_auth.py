from app.services.payment_service import create_razorpay_order

try:
    result = create_razorpay_order(
        amount_inr=10,
        receipt="auth_test_001"
    )

    print("RAZORPAY AUTHENTICATION SUCCESSFUL")
    print(result)

except Exception as error:
    print("RAZORPAY AUTHENTICATION FAILED")
    print(error)