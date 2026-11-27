import sqlite3
import tempfile

from pathlib import Path
from unittest.mock import patch

from app.services.payment_recovery_service import (
    inspect_payment_recovery
)


def setup_database(db_path):

    conn = sqlite3.connect(db_path)

    try:
        conn.executescript("""
            CREATE TABLE carts (
                cart_id INTEGER PRIMARY KEY,
                customer_id TEXT NOT NULL,
                status TEXT NOT NULL
            );

            CREATE TABLE orders (
                order_id INTEGER PRIMARY KEY,
                cart_id INTEGER NOT NULL,
                customer_id TEXT NOT NULL,
                order_status TEXT NOT NULL,
                total_amount REAL NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE payment_transactions (
                payment_record_id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL,
                razorpay_order_id TEXT NOT NULL UNIQUE,
                amount INTEGER NOT NULL,
                currency TEXT NOT NULL,
                payment_status TEXT NOT NULL
            );

            INSERT INTO carts VALUES
                (1, 'CUSTOMER_1', 'ACTIVE'),
                (2, 'CUSTOMER_1', 'CHECKED_OUT'),
                (3, 'CUSTOMER_1', 'CHECKED_OUT'),
                (4, 'CUSTOMER_1', 'CHECKED_OUT'),
                (5, 'CUSTOMER_1', 'CHECKED_OUT'),
                (6, 'CUSTOMER_1', 'CHECKED_OUT');

            INSERT INTO orders (
                order_id,
                cart_id,
                customer_id,
                order_status,
                total_amount
            )
            VALUES
                (2, 2, 'CUSTOMER_1', 'PAID', 100),
                (3, 3, 'CUSTOMER_1', 'PENDING', 200),
                (4, 4, 'CUSTOMER_1', 'PENDING', 300),
                (5, 5, 'CUSTOMER_1', 'PENDING', 400),
                (6, 6, 'CUSTOMER_1', 'PAYMENT_INIT_FAILED', 500),
                (7, 6, 'CUSTOMER_1', 'PENDING', 500);

            INSERT INTO payment_transactions (
                payment_record_id,
                order_id,
                razorpay_order_id,
                amount,
                currency,
                payment_status
            )
            VALUES
                (1, 2, 'rzp_paid', 10000, 'INR', 'SUCCESS'),
                (2, 3, 'rzp_pending', 20000, 'INR', 'PENDING'),
                (3, 5, 'rzp_mismatch', 40000, 'INR', 'SUCCESS');
        """)

        conn.commit()

    finally:
        conn.close()


def connection_factory(db_path):

    def get_test_connection():

        conn = sqlite3.connect(
            db_path,
            timeout=10
        )

        conn.row_factory = sqlite3.Row

        return conn

    return get_test_connection


def run_tests():

    with tempfile.TemporaryDirectory() as directory:

        db_path = Path(directory) / "payment_recovery_test.db"

        setup_database(db_path)

        with patch(
            "app.services.payment_recovery_service.get_connection",
            side_effect=connection_factory(db_path)
        ):

            result = inspect_payment_recovery(
                cart_id=1,
                customer_id="CUSTOMER_1"
            )

            assert result["decision"] == "NO_ORDER"
            print("PASS: No existing order")

            result = inspect_payment_recovery(
                cart_id=2,
                customer_id="CUSTOMER_1"
            )

            assert result["decision"] == "ALREADY_PAID"
            print("PASS: Already paid order detected")

            result = inspect_payment_recovery(
                cart_id=3,
                customer_id="CUSTOMER_1"
            )

            assert result["decision"] == "EXISTING_PAYMENT_FOUND"
            assert result["razorpay_order_id"] == "rzp_pending"
            print("PASS: Existing pending payment detected")

            result = inspect_payment_recovery(
                cart_id=4,
                customer_id="CUSTOMER_1"
            )

            assert result["decision"] == "PAYMENT_RECORD_MISSING"
            print("PASS: Missing payment record detected")

            result = inspect_payment_recovery(
                cart_id=5,
                customer_id="CUSTOMER_1"
            )

            assert (
                result["decision"]
                == "MANUAL_RECONCILIATION_REQUIRED"
            )
            print("PASS: Payment/order mismatch detected")

            result = inspect_payment_recovery(
                cart_id=6,
                customer_id="CUSTOMER_1"
            )

            assert (
                result["decision"]
                == "MANUAL_RECONCILIATION_REQUIRED"
            )
            print("PASS: Duplicate historical orders detected")

            try:
                inspect_payment_recovery(
                    cart_id=2,
                    customer_id="OTHER_CUSTOMER"
                )

            except ValueError:
                print("PASS: Cross-customer access blocked")

            else:
                raise AssertionError(
                    "Cross-customer payment recovery was allowed."
                )

    print("\nPAYMENT RECOVERY TESTS PASSED")


if __name__ == "__main__":
    run_tests()