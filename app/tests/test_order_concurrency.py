import sqlite3
import tempfile
import threading

from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from app.services.order_service import create_order_from_cart


def setup_database(db_path):

    conn = sqlite3.connect(db_path)

    try:
        conn.executescript("""
            CREATE TABLE carts (
                cart_id INTEGER PRIMARY KEY,
                customer_id TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE medicines (
                product_id INTEGER PRIMARY KEY,
                product_name TEXT NOT NULL,
                price_inr REAL NOT NULL
            );

            CREATE TABLE cart_items (
                cart_item_id INTEGER PRIMARY KEY,
                cart_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL
            );


            CREATE TABLE payment_reconciliation_holds (
                cart_id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL,
                reason TEXT NOT NULL
            );

            CREATE TABLE orders (

                order_id INTEGER PRIMARY KEY AUTOINCREMENT,
                cart_id INTEGER NOT NULL,
                customer_id TEXT NOT NULL,
                order_status TEXT NOT NULL,
                total_amount REAL NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE order_items (
                order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL
            );

            INSERT INTO carts (
                cart_id,
                customer_id,
                status
            )
            VALUES (
                1,
                'CUSTOMER_1',
                'ACTIVE'
            );

            INSERT INTO medicines (
                product_id,
                product_name,
                price_inr
            )
            VALUES (
                100,
                'TEST Paracetamol 500 mg',
                25
            );

            INSERT INTO cart_items (
                cart_item_id,
                cart_id,
                product_id,
                quantity
            )
            VALUES (
                1,
                1,
                100,
                2
            );
        """)

        conn.commit()

    finally:
        conn.close()


def get_connection_factory(db_path):

    def test_connection():

        conn = sqlite3.connect(
            db_path,
            timeout=15
        )

        conn.row_factory = sqlite3.Row

        conn.execute("PRAGMA foreign_keys = ON")

        return conn

    return test_connection


def run_concurrent_checkout(db_path):

    barrier = threading.Barrier(2)

    def checkout_worker():

        barrier.wait(timeout=10)

        try:
            result = create_order_from_cart(
                cart_id=1,
                customer_id="CUSTOMER_1",
                expected_snapshot={
                    "cart_id": 1,
                    "items": [[100, 2, "25.00"]],
                    "total_amount": "50.00"
                }
            )

            return {
                "status": "SUCCESS",
                "result": result
            }

        except ValueError as exc:

            return {
                "status": "REJECTED",
                "message": str(exc)
            }

    with (
        patch(
            "app.services.order_service.get_connection",
            side_effect=get_connection_factory(db_path)
        ),
        patch(
            "app.services.order_service.validate_payment_eligibility",
            return_value={
                "payment_decision": "PAYMENT_ALLOWED",
                "pending_prescription_review": False,
                "items": [{"product_id": 100, "prescription_status": "FALSE"}]
            }
        )
    ):

        with ThreadPoolExecutor(max_workers=2) as executor:

            futures = [
                executor.submit(checkout_worker)
                for _ in range(2)
            ]

            results = [
                future.result(timeout=30)
                for future in futures
            ]

    return results


def verify_database(db_path):

    conn = sqlite3.connect(db_path)

    conn.row_factory = sqlite3.Row

    try:

        orders = conn.execute("""
            SELECT COUNT(*) AS total
            FROM orders
        """).fetchone()["total"]

        order_items = conn.execute("""
            SELECT COUNT(*) AS total
            FROM order_items
        """).fetchone()["total"]

        cart = conn.execute("""
            SELECT status
            FROM carts
            WHERE cart_id = 1
        """).fetchone()

        return orders, order_items, cart["status"]

    finally:
        conn.close()


def run_tests():

    with tempfile.TemporaryDirectory() as directory:

        db_path = Path(directory) / "concurrency_test.db"

        setup_database(db_path)

        results = run_concurrent_checkout(db_path)

        successes = [
            result
            for result in results
            if result["status"] == "SUCCESS"
        ]

        rejected = [
            result
            for result in results
            if result["status"] == "REJECTED"
        ]

        assert len(successes) == 1, (
            f"Expected one successful checkout, got: {results}"
        )

        print("PASS: Exactly one checkout succeeded")

        assert len(rejected) == 1, (
            f"Expected one rejected checkout, got: {results}"
        )

        print("PASS: Duplicate concurrent checkout rejected")

        orders, order_items, cart_status = verify_database(db_path)

        assert orders == 1, (
            f"Expected one order, found {orders}"
        )

        print("PASS: Exactly one order created")

        assert order_items == 1, (
            f"Expected one order item, found {order_items}"
        )

        print("PASS: No duplicate order items")

        assert cart_status == "CHECKED_OUT", (
            f"Unexpected cart status: {cart_status}"
        )

        print("PASS: Cart marked CHECKED_OUT")

    print("\nORDER CONCURRENCY TEST PASSED")


if __name__ == "__main__":
    run_tests()