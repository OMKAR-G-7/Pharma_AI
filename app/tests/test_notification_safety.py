import os

from unittest.mock import patch

from app.agents.notification_agent import NotificationAgent


TEST_EMAIL = "test@example.com"


def run_tests():

    agent = NotificationAgent()

    notification = {
        "notification_id": 1,
        "customer_id": "TEST_CUSTOMER",
        "email": TEST_EMAIL,
        "full_name": "Test Customer",
        "event_type": "PAYMENT_SUCCESS",
        "order_id": 1,
        "submission_id": None
    }

    with (
        patch.dict(os.environ, {
            "NOTIFICATION_ENABLED": "true",
            "NOTIFICATION_MODE": "TEST",
            "NOTIFICATION_TEST_EMAIL": TEST_EMAIL
        }),
        patch(
            "app.agents.notification_agent.claim_notification"
        ) as claim,
        patch(
            "app.agents.notification_agent.send_notification_email"
        ) as send,
        patch(
            "app.agents.notification_agent.mark_notification_sent"
        ) as sent,
        patch(
            "app.agents.notification_agent.mark_notification_failed"
        ) as failed
    ):

        # TEST 1: Another customer's notification.

        claim.return_value = {
            **notification,
            "email": "other@example.com"
        }

        result = agent.process_notification(1)

        assert result["decision"] == "TEST_ACCOUNT_MISMATCH"

        send.assert_not_called()

        sent.assert_not_called()

        failed.assert_called_once()

        print("PASS: Cross-customer notification blocked")

        # TEST 2: Missing customer email.

        failed.reset_mock()

        claim.return_value = {
            **notification,
            "email": None
        }

        result = agent.process_notification(1)

        assert result["decision"] == "TEST_ACCOUNT_MISMATCH"

        send.assert_not_called()

        print("PASS: Missing customer email blocked")

        # TEST 3: Authorized test customer.

        failed.reset_mock()

        claim.return_value = notification

        send.return_value = {
            "status": "SENT"
        }

        agent.process_notification(1)

        send.assert_called_once()

        assert send.call_args.kwargs[
            "customer_email"
        ] == TEST_EMAIL

        sent.assert_called_once()

        failed.assert_not_called()

        print("PASS: Authorized test notification permitted")

        # TEST 4: Already claimed notification.

        send.reset_mock()

        claim.return_value = None

        result = agent.process_notification(1)

        assert result["decision"] == "SKIPPED"

        send.assert_not_called()

        print("PASS: Duplicate notification delivery prevented")

        # TEST 5: Notifications disabled.

        claim.reset_mock()

        with patch.dict(os.environ, {
            "NOTIFICATION_ENABLED": "false"
        }):

            result = agent.process_notification(1)

            assert result["decision"] == "DISABLED"

            claim.assert_not_called()

            send.assert_not_called()

        print("PASS: Disabled notifications cannot send email")

        # TEST 6: Unsupported notification mode.

        with patch.dict(os.environ, {
            "NOTIFICATION_MODE": "PRODUCTION"
        }):

            assert agent.is_enabled() is False

        print("PASS: Unsupported delivery mode blocked")

    print("\nALL NOTIFICATION SAFETY TESTS PASSED")


if __name__ == "__main__":

    run_tests()