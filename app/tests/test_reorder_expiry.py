import unittest

from unittest.mock import patch

from app.services.reorder_selection_service import (
    is_reorder_snapshot_valid,
    resolve_reorder_selection
)


class TestReorderExpiry(unittest.TestCase):

    def snapshot(self, timestamp):

        return [{
            "product_id": 1,
            "product_name": "DEMO Testamine",
            "created_at": timestamp
        }]

    @patch(
        "app.services.reorder_selection_service.time.time",
        return_value=1000
    )
    def test_valid_snapshot(self, mock_time):

        self.assertTrue(
            is_reorder_snapshot_valid(
                self.snapshot(900)
            )
        )

    @patch(
        "app.services.reorder_selection_service.time.time",
        return_value=1000
    )
    def test_expired_snapshot(self, mock_time):

        self.assertFalse(
            is_reorder_snapshot_valid(
                self.snapshot(700)
            )
        )

    def test_empty_snapshot(self):

        self.assertFalse(
            is_reorder_snapshot_valid([])
        )

    def test_missing_timestamp(self):

        self.assertFalse(
            is_reorder_snapshot_valid([
                {"product_id": 1}
            ])
        )

    def test_invalid_timestamp(self):

        self.assertFalse(
            is_reorder_snapshot_valid(
                self.snapshot("invalid")
            )
        )

    def test_nan_timestamp(self):

        self.assertFalse(
            is_reorder_snapshot_valid(
                self.snapshot(float("nan"))
            )
        )

    def test_infinite_timestamp(self):

        self.assertFalse(
            is_reorder_snapshot_valid(
                self.snapshot(float("inf"))
            )
        )

    @patch(
        "app.services.reorder_selection_service.time.time",
        return_value=1000
    )
    def test_future_timestamp(self, mock_time):

        self.assertFalse(
            is_reorder_snapshot_valid(
                self.snapshot(1001)
            )
        )

    @patch(
        "app.services.reorder_selection_service.time.time",
        return_value=1000
    )
    @patch(
        "app.services.reorder_selection_service."
        "get_reorder_recommendations"
    )
    def test_expired_selection_blocked(
        self,
        mock_recommendations,
        mock_time
    ):

        with self.assertRaisesRegex(
            ValueError, "expired"
        ):

            resolve_reorder_selection(
                customer_id="TEST_CUSTOMER",
                snapshot=self.snapshot(600),
                selection=1
            )

        mock_recommendations.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)