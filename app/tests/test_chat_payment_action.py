from unittest.mock import patch
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.agents.chat_agent import chat_graph
from app.tests.test_utils import create_test_customer
from app.services.cart_service import create_cart
from app.services.confirmation_service import stamp_confirmation


CUSTOMER_ID = create_test_customer()
CART_ID = create_cart(CUSTOMER_ID)

def fake_state(stage=None, cart_id=None):

    pending = None

    if stage:
        pending = stamp_confirmation(
            {
                "stage": stage,
                "cart_id": cart_id
            },
            None
        )

    return {
        "pending_order": pending
    }

def authenticated_client():
    client = TestClient(app)

    # Create a signed session cookie using the application's
    # configured SessionMiddleware.
    from itsdangerous import TimestampSigner
    import base64
    import json
    import os

    secret = os.getenv(
        "SESSION_SECRET",
        "local-development-secret-change-before-deployment"
    )

    from app.services.conversation_service import create_conversation_session

    session_data = json.dumps({
        "customer_id": CUSTOMER_ID,
        "role": "CUSTOMER",
        "conversation_session_id": create_conversation_session()
    }).encode("utf-8")

    encoded = base64.b64encode(
        session_data
    ).decode("utf-8")

    signed = TimestampSigner(secret).sign(
        encoded.encode("utf-8")
    ).decode("utf-8")

    client.cookies.set("session", signed)

    return client


def test_payment_action(
    previous_stage,
    new_stage,
    expected_action
):
    client = authenticated_client()

    with patch.object(
        chat_graph,
        "get_state"
    ) as mock_get_state, patch(
        "app.agents.supervisor_agent.run_chat_agent"
    ) as mock_agent:

        mock_get_state.return_value = SimpleNamespace(
            values=fake_state(previous_stage, CART_ID)
        )

        mock_agent.return_value = {
            **fake_state(new_stage, CART_ID),
            "response": "Test assistant response",
            "intent": None
        }

        response = client.post(
            "/api/chat",
            json={"message": "yes"}
        )

        assert response.status_code == 200, (
            response.text
        )

        data = response.json()

        assert data["stage"] == new_stage

        if expected_action is None:
            assert data["action"] is None
        else:
            assert data["action"]["type"] == expected_action
            assert data["action"]["cart_id"] == CART_ID

        print(
            f"PASS: {previous_stage} -> {new_stage} "
            f"produced {expected_action}"
        )


def test_unauthenticated():
    client = TestClient(app)

    response = client.post(
        "/api/chat",
        json={"message": "yes"}
    )

    assert response.status_code == 401

    print("PASS: Unauthenticated request blocked")


def run_tests():
    print("\nStarting chat payment action integration tests...")

    test_payment_action(
        previous_stage="ASK_CHECKOUT",
        new_stage="CHECKOUT_VALIDATED",
        expected_action="AWAIT_PAYMENT_CONFIRMATION"
    )

    test_payment_action(
        previous_stage="CHECKOUT_VALIDATED",
        new_stage="PAYMENT_READY",
        expected_action="INITIATE_PAYMENT"
    )

    test_payment_action(
        previous_stage="PAYMENT_READY",
        new_stage="PAYMENT_READY",
        expected_action=None
    )

    test_unauthenticated()

    print("\nALL CHAT PAYMENT ACTION TESTS PASSED")


if __name__ == "__main__":
    run_tests()