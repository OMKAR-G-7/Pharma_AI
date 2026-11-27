from app.services.payment_service import create_razorpay_order

try:
    order = create_razorpay_order(
        amount_inr=100.00,
        receipt="pharmagent_test_001"
    )

    print("\nRAZORPAY TEST ORDER")
    print("===================")

    for key, value in order.items():
        print(f"{key}: {value}")

except Exception as error:
    print("PAYMENT ERROR:", error)