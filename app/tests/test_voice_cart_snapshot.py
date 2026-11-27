import sqlite3
import tempfile

from pathlib import Path
from contextlib import closing
from unittest.mock import patch

from app.services import cart_service


def setup_database(db_path):

    with closing(sqlite3.connect(db_path)) as conn:

        conn.executescript("""
            CREATE TABLE carts (
                cart_id INTEGER PRIMARY KEY,
                customer_id TEXT NOT NULL,
                status TEXT NOT NULL,
                updated_at TIMESTAMP
            );

            CREATE TABLE cart_items (
                cart_item_id INTEGER PRIMARY KEY,
                cart_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                UNIQUE(cart_id, product_id)
            );

            INSERT INTO carts
            VALUES (1, 'TEST_CUSTOMER', 'ACTIVE', NULL);

            INSERT INTO cart_items
            VALUES (1, 1, 100, 2);

            INSERT INTO cart_items
            VALUES (2, 1, 200, 1);
        """)

        conn.commit()


def run_tests():

    with tempfile.TemporaryDirectory() as directory:

        db_path = Path(directory) / "voice_cart.db"

        setup_database(db_path)

        connections = []

        def get_connection():

            conn = sqlite3.connect(db_path)

            conn.row_factory = sqlite3.Row

            connections.append(conn)

            return conn

        def snapshot():

            with closing(sqlite3.connect(db_path)) as conn:

                return [
                    list(row)
                    for row in conn.execute("""
                        SELECT product_id, quantity
                        FROM cart_items
                        WHERE cart_id = 1
                        ORDER BY product_id
                    """).fetchall()
                ]

        original_snapshot = [[100, 2], [200, 1]]

        try:

            with (
                patch.object(
                    cart_service,
                    "get_connection",
                    side_effect=get_connection
                ),
                patch.object(
                    cart_service,
                    "validate_cart_stock"
                )
            ):

                # TEST 1: Valid confirmed quantity change.

                cart_service.update_cart_quantity(
                    cart_id=1,
                    product_id=100,
                    quantity=3,
                    customer_id="TEST_CUSTOMER",
                    expected_items=original_snapshot
                )

                assert snapshot() == [[100, 3], [200, 1]]

                print("PASS: Confirmed quantity change")

                # TEST 2: Stale quantity confirmation.

                try:

                    cart_service.update_cart_quantity(
                        cart_id=1,
                        product_id=100,
                        quantity=5,
                        customer_id="TEST_CUSTOMER",
                        expected_items=original_snapshot
                    )

                except ValueError as error:

                    assert "cart has changed" in str(error)

                else:

                    raise AssertionError(
                        "Stale quantity confirmation accepted"
                    )

                assert snapshot() == [[100, 3], [200, 1]]

                print("PASS: Stale quantity change blocked")

                # TEST 3: Stale removal confirmation.

                try:

                    cart_service.remove_from_cart(
                        cart_id=1,
                        product_id=200,
                        customer_id="TEST_CUSTOMER",
                        expected_items=original_snapshot
                    )

                except ValueError as error:

                    assert "cart has changed" in str(error)

                else:

                    raise AssertionError(
                        "Stale removal accepted"
                    )

                assert snapshot() == [[100, 3], [200, 1]]

                print("PASS: Stale removal blocked")

                # TEST 4: Unauthorized customer.

                try:

                    cart_service.remove_from_cart(
                        cart_id=1,
                        product_id=200,
                        customer_id="OTHER_CUSTOMER",
                        expected_items=snapshot()
                    )

                except ValueError:

                    pass

                else:

                    raise AssertionError(
                        "Unauthorized removal accepted"
                    )

                assert snapshot() == [[100, 3], [200, 1]]

                print("PASS: Customer ownership enforced")

                # TEST 5: Valid confirmed removal.

                cart_service.remove_from_cart(
                    cart_id=1,
                    product_id=200,
                    customer_id="TEST_CUSTOMER",
                    expected_items=snapshot()
                )

                assert snapshot() == [[100, 3]]

                print("PASS: Confirmed removal successful")

                # TEST 6: Manual cart remains supported.

                cart_service.update_cart_quantity(
                    cart_id=1,
                    product_id=100,
                    quantity=4,
                    customer_id="TEST_CUSTOMER"
                )

                assert snapshot() == [[100, 4]]

                print("PASS: Manual cart remains compatible")

        finally:

            for conn in connections:
                conn.close()

    print("\nALL VOICE CART SNAPSHOT TESTS PASSED")


if __name__ == "__main__":

    run_tests()