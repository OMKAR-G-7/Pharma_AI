from unittest.mock import patch, call

from app.workers import fulfillment_worker as worker


def run_tests():

    worker._stop_event.clear()

    with patch.object(
        worker,
        "order_management_agent"
    ) as agent:

        # TEST 1: Automation disabled.

        agent.is_enabled.return_value = False

        worker.recover_automation_enrollment()

        agent.get_unenrolled_orders.assert_not_called()

        agent.enroll_order.assert_not_called()

        print("PASS: Disabled automation cannot enroll orders")

        # TEST 2: Recover missing enrollment.

        agent.is_enabled.return_value = True

        agent.get_unenrolled_orders.return_value = [
            {"order_id": 101}
        ]

        agent.enroll_order.return_value = True

        worker.recover_automation_enrollment()

        agent.enroll_order.assert_called_once_with(101)

        print("PASS: Missing enrollment recovered")

        # TEST 3: One failure must not block other orders.

        agent.enroll_order.reset_mock()

        agent.get_unenrolled_orders.return_value = [
            {"order_id": 101},
            {"order_id": 102}
        ]

        agent.enroll_order.side_effect = [
            RuntimeError("Simulated enrollment failure"),
            True
        ]

        with patch.object(worker.logger, "exception"):

            worker.recover_automation_enrollment()

        assert agent.enroll_order.call_args_list == [
            call(101),
            call(102)
        ]

        print("PASS: Failed enrollment does not block other orders")

        # TEST 4: Failed enrollment retried next cycle.

        agent.enroll_order.reset_mock()

        agent.enroll_order.side_effect = None

        agent.enroll_order.return_value = True

        agent.get_unenrolled_orders.return_value = [
            {"order_id": 101}
        ]

        worker.recover_automation_enrollment()

        agent.enroll_order.assert_called_once_with(101)

        print("PASS: Failed enrollment retried successfully")

        # TEST 5: No pending enrollments.

        agent.enroll_order.reset_mock()

        agent.get_unenrolled_orders.return_value = []

        worker.recover_automation_enrollment()

        agent.enroll_order.assert_not_called()

        print("PASS: No unnecessary enrollment attempts")

        # TEST 6: Worker shutdown respected.

        agent.get_unenrolled_orders.return_value = [
            {"order_id": 103}
        ]

        worker._stop_event.set()

        try:

            worker.recover_automation_enrollment()

            agent.enroll_order.assert_not_called()

        finally:

            worker._stop_event.clear()

        print("PASS: Worker shutdown respected")

    print("\nALL AUTOMATION RECOVERY TESTS PASSED")


if __name__ == "__main__":

    run_tests()