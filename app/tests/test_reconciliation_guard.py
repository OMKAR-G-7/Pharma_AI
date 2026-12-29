import sqlite3
import unittest

from app.services.reconciliation_guard_service import (
    ensure_no_reconciliation_hold
)


class TestReconciliationGuard(unittest.TestCase):

    def setUp(self):

        self.conn = sqlite3.connect(":memory:")

        self.conn.execute("""
            CREATE TABLE payment_reconciliation_holds (
                cart_id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL,
                reason TEXT NOT NULL
            )
        """)

    def tearDown(self):

        self.conn.close()

    def add_hold(self, cart_id, order_id):

        self.conn.execute("""
            INSERT INTO payment_reconciliation_holds (
                cart_id,
                order_id,
                reason
            )
            VALUES (?, ?, 'TEST HOLD')
        """, (cart_id, order_id))

    def test_clear_order_allowed(self):

        ensure_no_reconciliation_hold(
            self.conn, 1, 10
        )

    def test_matching_order_blocked(self):

        self.add_hold(20, 1)

        with self.assertRaisesRegex(
            ValueError, "reconciliation"
        ):

            ensure_no_reconciliation_hold(
                self.conn, 1, 10
            )

    def test_matching_cart_blocked(self):

        self.add_hold(10, 2)

        with self.assertRaises(ValueError):

            ensure_no_reconciliation_hold(
                self.conn, 1, 10
            )

    def test_matching_order_and_cart_blocked(self):

        self.add_hold(10, 1)

        with self.assertRaises(ValueError):

            ensure_no_reconciliation_hold(
                self.conn, 1, 10
            )

    def test_unrelated_hold_allowed(self):

        self.add_hold(20, 2)

        ensure_no_reconciliation_hold(
            self.conn, 1, 10
        )

    def test_resolved_hold_allowed(self):

        self.add_hold(10, 1)

        self.conn.execute("""
            DELETE FROM payment_reconciliation_holds
            WHERE cart_id = 10
        """)

        ensure_no_reconciliation_hold(
            self.conn, 1, 10
        )

    def test_missing_table_fails_closed(self):

        self.conn.execute("""
            DROP TABLE payment_reconciliation_holds
        """)

        with self.assertRaises(sqlite3.OperationalError):

            ensure_no_reconciliation_hold(
                self.conn, 1, 10
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)