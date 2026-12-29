import unittest

from app.services.agent_monitor import resolve_outcome
from app.services.explainability_service import (
    DECISION_EXPLANATIONS
)


class TestOrderManagementMonitoring(unittest.TestCase):

    def resolve(self, result):

        return resolve_outcome(
            "OrderManagementAgent",
            result
        )

    def test_disabled(self):

        self.assertEqual(
            self.resolve({"decision": "DISABLED"}),
            ("SKIPPED", "DISABLED", {})
        )

    def test_review_required(self):

        self.assertEqual(
            self.resolve({"decision": "REVIEW_REQUIRED"}),
            ("REVIEW_REQUIRED", "REVIEW_REQUIRED", {})
        )

    def test_no_action(self):

        self.assertEqual(
            self.resolve(None),
            ("SKIPPED", "NO_ACTION", {})
        )

    def test_already_updated(self):

        self.assertEqual(
            self.resolve({"decision": "ALREADY_UPDATED"}),
            ("SKIPPED", "ALREADY_UPDATED", {})
        )

    def test_successful_transition(self):

        self.assertEqual(
            self.resolve({
                "decision": "SUCCESS",
                "previous_status": "PROCESSING",
                "order_status": "PACKED"
            }),
            ("SUCCESS", "ORDER_PROGRESSED", {})
        )

    def test_unchanged_status(self):

        self.assertEqual(
            self.resolve({
                "decision": "SUCCESS",
                "previous_status": "PACKED",
                "order_status": "PACKED"
            }),
            ("REVIEW_REQUIRED", "UNKNOWN", {})
        )

    def test_incomplete_result(self):

        self.assertEqual(
            self.resolve({"decision": "SUCCESS"}),
            ("REVIEW_REQUIRED", "UNKNOWN", {})
        )

    def test_invalid_result(self):

        self.assertEqual(
            self.resolve("invalid"),
            ("REVIEW_REQUIRED", "UNKNOWN", {})
        )

    def test_unknown_decision(self):

        self.assertEqual(
            self.resolve({"decision": "INVALID"}),
            ("REVIEW_REQUIRED", "UNKNOWN", {})
        )

    def test_explanations_available(self):

        for decision in (
            "ORDER_PROGRESSED",
            "ALREADY_UPDATED",
            "NO_ACTION",
            "DISABLED",
            "REVIEW_REQUIRED"
        ):

            self.assertIn(
                decision,
                DECISION_EXPLANATIONS
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)