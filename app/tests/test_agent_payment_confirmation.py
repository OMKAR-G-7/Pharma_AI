from copy import deepcopy
from unittest.mock import patch

from langchain_core.messages import HumanMessage

from app.agents.chat_agent import clarification_handler

from app.services.cart_service import get_checkout_snapshot


CUSTOMER_ID = "TEST_PAYMENT_CUSTOMER"

CART_ID = 12


TEST_CART = {
    "cart_id": CART_ID,
    "customer_id": CUSTOMER_ID,
    "status": "ACTIVE",
    "items": [
        {
            "product_id": 100,
            "product_name": "DEMO Paracetamol 500 mg Tablet",
            "quantity": 2,
            "price": 25.0,
            "subtotal": 50.0
        }
    ],
    "total_amount": 50.0
}


PAYMENT_ALLOWED = {
    "payment_decision": "PAYMENT_ALLOWED",
    "pending_prescription_review": False,
    "items": []
}


PAYMENT_HOLD = {
    "payment_decision": "HOLD",
    "pending_prescription_review": False,
    "items": [
        {
            "product_id": 100,
            "product_name": "DEMO Paracetamol 500 mg Tablet",
            "inventory_status": "AVAILABLE",
            "prescription_status": "TRUE",
            "prescription_verification_status": "MISSING"
        }
    ]
}


def make_state(stage, message):

    return {
        "messages": [
            HumanMessage(content=message)
        ],
        "pending_order": {
            "medicine": "Paracetamol",
            "quantity": 2,
            "form": "Tablet",
            "stage": stage,
            "cart_id": CART_ID,
            "checkout_snapshot": get_checkout_snapshot(
                TEST_CART
            )
        }
    }


def make_config():

    return {
        "configurable": {
            "customer_id": CUSTOMER_ID,
            "thread_id": "test-payment-confirmation"
        }
    }


def execute(stage, message):

    return clarification_handler(
        make_state(stage, message),
        make_config()
    )


def test_payment_confirmed():

    with (
        patch(
            "app.agents.chat_agent.get_cart",
            return_value=deepcopy(TEST_CART)
        ),
        patch(
            "app.agents.chat_agent.validate_payment_eligibility",
            return_value=PAYMENT_ALLOWED
        ) as validation
    ):

        result = execute(
            "CHECKOUT_VALIDATED",
            "yes"
        )

        assert (
            result["pending_order"]["stage"]
            == "PAYMENT_READY"
        )

        validation.assert_called_once_with(
            cart_id=CART_ID,
            customer_id=CUSTOMER_ID
        )

        print("PASS: Payment confirmation revalidates checkout")


def test_payment_cancelled():

    with patch(
        "app.agents.chat_agent.validate_payment_eligibility"
    ) as validation:

        result = execute(
            "CHECKOUT_VALIDATED",
            "no"
        )

        assert result["pending_order"] is None

        validation.assert_not_called()

        print("PASS: Customer can cancel payment")


def test_checkout_hold():

    with (
        patch(
            "app.agents.chat_agent.get_cart",
            return_value=deepcopy(TEST_CART)
        ),
        patch(
            "app.agents.chat_agent.validate_payment_eligibility",
            return_value=PAYMENT_HOLD
        )
    ):

        result = execute(
            "CHECKOUT_VALIDATED",
            "yes"
        )

        assert (
            result["pending_order"]["stage"]
            == "CHECKOUT_ON_HOLD"
        )

        assert "prescription" in result["response"].lower()

        print("PASS: Prescription HOLD blocks payment")


def test_unclear_confirmation():

    with patch(
        "app.agents.chat_agent.validate_payment_eligibility"
    ) as validation:

        result = execute(
            "CHECKOUT_VALIDATED",
            "maybe"
        )

        assert "yes/no" in result["response"].lower()

        validation.assert_not_called()

        print("PASS: Unclear confirmation requests clarification")


def test_hold_retry():

    with (
        patch(
            "app.agents.chat_agent.get_cart",
            return_value=deepcopy(TEST_CART)
        ),
        patch(
            "app.agents.chat_agent.validate_payment_eligibility",
            return_value=PAYMENT_ALLOWED
        )
    ):

        result = execute(
            "CHECKOUT_ON_HOLD",
            "retry"
        )

        assert (
            result["pending_order"]["stage"]
            == "CHECKOUT_VALIDATED"
        )

        print("PASS: Resolved checkout returns to confirmation")


def test_changed_cart():

    changed_cart = deepcopy(TEST_CART)

    changed_cart["items"][0]["quantity"] = 3

    changed_cart["items"][0]["subtotal"] = 75.0

    changed_cart["total_amount"] = 75.0

    with (
        patch(
            "app.agents.chat_agent.get_cart",
            return_value=changed_cart
        ),
        patch(
            "app.agents.chat_agent.validate_payment_eligibility",
            return_value=PAYMENT_ALLOWED
        )
    ):

        result = execute(
            "CHECKOUT_VALIDATED",
            "yes"
        )

        assert (
            result["pending_order"]["stage"]
            == "CHECKOUT_VALIDATED"
        )

        assert "changed" in result["response"].lower()

        assert (
            result["pending_order"]["checkout_snapshot"]
            == get_checkout_snapshot(changed_cart)
        )

        print("PASS: Changed cart requires fresh confirmation")


def test_wrong_customer():

    wrong_cart = deepcopy(TEST_CART)

    wrong_cart["customer_id"] = "OTHER_CUSTOMER"

    with (
        patch(
            "app.agents.chat_agent.get_cart",
            return_value=wrong_cart
        ),
        patch(
            "app.agents.chat_agent.validate_payment_eligibility"
        ) as validation
    ):

        result = execute(
            "CHECKOUT_VALIDATED",
            "yes"
        )

        assert result["pending_order"] is None

        validation.assert_not_called()

        print("PASS: Another customer's cart cannot be confirmed")



def test_natural_language_payment_confirmation():

    messages = [
        "Yes, confirm payment.",
        "Yes, proceed with payment.",
        "Yes, please proceed with payment.",
        "Confirm payment",
        "Pay now"
    ]

    for message in messages:

        with (
            patch(
                "app.agents.chat_agent.get_cart",
                return_value=deepcopy(TEST_CART)
            ),
            patch(
                "app.agents.chat_agent.validate_payment_eligibility",
                return_value=PAYMENT_ALLOWED
            ) as validation
        ):

            result = execute(
                "CHECKOUT_VALIDATED",
                message
            )

            assert (
                result["pending_order"]["stage"]
                == "PAYMENT_READY"
            ), message

            validation.assert_called_once_with(
                cart_id=CART_ID,
                customer_id=CUSTOMER_ID
            )

            print(f"PASS: {message}")


def test_unsafe_payment_confirmation():

    messages = [
        "Maybe pay now",
        "Do not confirm payment",
        "Should I proceed with payment?",
        "Yes, but not now",
        "Confirm payment later",
        "Yes, if the price changes"
    ]

    for message in messages:

        with patch(
            "app.agents.chat_agent.validate_payment_eligibility"
        ) as validation:

            result = execute(
                "CHECKOUT_VALIDATED",
                message
            )

            pending = result.get("pending_order") or {}

            assert pending.get("stage") != "PAYMENT_READY"

            validation.assert_not_called()

            print(f"PASS: Unsafe confirmation blocked: {message}")


def run_tests():

    print("\n===== AGENT PAYMENT CONFIRMATION =====\n")

    test_payment_confirmed()

    test_payment_cancelled()

    test_checkout_hold()

    test_unclear_confirmation()

    test_hold_retry()

    test_changed_cart()

    test_wrong_customer()

    test_natural_language_payment_confirmation()

    test_unsafe_payment_confirmation()

    print("\nALL AGENT PAYMENT CONFIRMATION TESTS PASSED")


if __name__ == "__main__":

    run_tests()