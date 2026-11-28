import sqlite3
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from contextlib import closing

from app.services import order_fulfillment_service as fulfillment
from app.services import admin_order_service as admin


class TestReconciliationIntegration(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.database = (
            Path(self.directory.name) / "integration.db"
        )

        with closing(self.connect()) as conn:

            conn.executescript("""
                CREATE TABLE customers (
                    customer_id TEXT PRIMARY KEY,
                    role TEXT,
                    password_hash TEXT
                );

                CREATE TABLE orders (
                    order_id INTEGER PRIMARY KEY,
                    customer_id TEXT,
                    cart_id INTEGER,
                    order_status TEXT
                );

                CREATE TABLE payment_reconciliation_holds (
                    cart_id INTEGER PRIMARY KEY,
                    order_id INTEGER NOT NULL,
                    reason TEXT NOT NULL
                );

                CREATE TABLE order_automation (
                    order_id INTEGER PRIMARY KEY,
                    automation_status TEXT,
                    next_action_at TEXT
                );

                INSERT INTO customers VALUES
                    ('TEST_ADMIN', 'ADMIN', NULL),
                    ('SYSTEM_ORDER_AGENT', 'SYSTEM', NULL);

                INSERT INTO orders VALUES
                    (1, 'TEST_CUSTOMER', 10,
                     'READY_FOR_FULFILLMENT');

                INSERT INTO payment_reconciliation_holds
                VALUES (10, 1, 'TEST HOLD');

                INSERT INTO order_automation VALUES
                    (1, 'ACTIVE', '2000-01-01');
            """)

            conn.commit()

    def connect(self):

        conn = sqlite3.connect(self.database)
        conn.row_factory = sqlite3.Row

        return conn

    def set_status(self, status):

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("""
                    UPDATE orders
                    SET order_status = ?
                    WHERE order_id = 1
                """, (status,))

    def assert_status(self, expected):

        with closing(self.connect()) as conn:

            status = conn.execute("""
                SELECT order_status
                FROM orders
                WHERE order_id = 1
            """).fetchone()[0]

            self.assertEqual(status, expected)

    def test_fulfillment_blocked(self):

        with patch.object(
            fulfillment, "DB_PATH", self.database
        ):

            with self.assertRaisesRegex(
                ValueError, "reconciliation"
            ):

                fulfillment.fulfill_order(
                    order_id=1,
                    customer_id="TEST_CUSTOMER"
                )

        self.assert_status("READY_FOR_FULFILLMENT")

    def test_manual_progression_blocked(self):

        self.set_status("PROCESSING")

        with patch.object(
            admin, "get_connection", self.connect
        ):

            with self.assertRaisesRegex(
                ValueError, "reconciliation"
            ):

                admin.update_admin_order_status(
                    order_id=1,
                    admin_id="TEST_ADMIN",
                    new_status="PACKED",
                    notes="Integration test"
                )

        self.assert_status("PROCESSING")

    def test_automatic_progression_blocked(self):

        self.set_status("PROCESSING")

        with (
            patch.object(
                admin, "get_connection", self.connect
            ),
            patch.object(
                admin, "INVENTORY_MODE", "DEMO"
            ),
            patch.object(
                admin,
                "ORDER_MANAGEMENT_MODE",
                "AUTOMATIC_DEMO"
            )
        ):

            with self.assertRaisesRegex(
                ValueError, "reconciliation"
            ):

                admin.update_admin_order_status(
                    order_id=1,
                    admin_id="SYSTEM_ORDER_AGENT",
                    new_status="PACKED",
                    notes="Integration test",
                    automated=True,
                    expected_status="PROCESSING"
                )

        self.assert_status("PROCESSING")

    def test_invalid_system_identity_blocked(self):

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("""
                    UPDATE customers
                    SET password_hash = 'INVALID'
                    WHERE customer_id = 'SYSTEM_ORDER_AGENT'
                """)

        self.set_status("PROCESSING")

        with (
            patch.object(
                admin, "get_connection", self.connect
            ),
            patch.object(
                admin, "INVENTORY_MODE", "DEMO"
            ),
            patch.object(
                admin,
                "ORDER_MANAGEMENT_MODE",
                "AUTOMATIC_DEMO"
            )
        ):

            with self.assertRaisesRegex(
                PermissionError, "system agent"
            ):

                admin.update_admin_order_status(
                    order_id=1,
                    admin_id="SYSTEM_ORDER_AGENT",
                    new_status="PACKED",
                    notes="Integration test",
                    automated=True,
                    expected_status="PROCESSING"
                )

        self.assert_status("PROCESSING")


if __name__ == "__main__":
    unittest.main(verbosity=2)