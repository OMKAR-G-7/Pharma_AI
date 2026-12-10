import sqlite3

from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from unittest.mock import patch

from app.services import agent_cart_service as service


def run_tests():

    with TemporaryDirectory() as directory:

        db_path = Path(directory) / "test_cart.db"

        def connect():

            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row

            return conn

        with closing(connect()) as conn, conn:

            conn.executescript("""
                CREATE TABLE carts (
                    cart_id INTEGER PRIMARY KEY,
                    customer_id TEXT NOT NULL,
                    cart_name TEXT,
                    status TEXT DEFAULT 'ACTIVE',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE cart_items (
                    cart_id INTEGER NOT NULL,
                    product_id INTEGER NOT NULL,
                    quantity INTEGER NOT NULL,
                    UNIQUE(cart_id, product_id)
                );

                CREATE TABLE agent_cart_actions (
                    action_id TEXT PRIMARY KEY,
                    customer_id TEXT NOT NULL,
                    cart_id INTEGER NOT NULL,
                    product_id INTEGER NOT NULL,
                    quantity INTEGER NOT NULL
                );
            """)

        def inventory(product_id, quantity):

            names = {
                100: "DEMO Medicine A",
                200: "DEMO Medicine B"
            }

            return {
                "status": (
                    "AVAILABLE"
                    if quantity <= 10
                    else "INSUFFICIENT_STOCK"
                ),
                "product_name": names[product_id]
            }

        def item(product_id, quantity, action_id):

            return {
                "product_id": product_id,
                "product_name": (
                    "DEMO Medicine A"
                    if product_id == 100
                    else "DEMO Medicine B"
                ),
                "quantity": quantity,
                "action_id": action_id
            }

        def snapshot():

            with closing(connect()) as conn:

                return (
                    [
                        tuple(row)
                        for row in conn.execute("""
                            SELECT cart_id, product_id, quantity
                            FROM cart_items
                            ORDER BY cart_id, product_id
                        """)
                    ],
                    conn.execute("""
                        SELECT COUNT(*)
                        FROM agent_cart_actions
                    """).fetchone()[0],
                    conn.execute("""
                        SELECT COUNT(*)
                        FROM carts
                    """).fetchone()[0]
                )

        def expect_rejection(customer_id, items):

            before = snapshot()

            try:

                service.add_agent_selected_products(
                    customer_id,
                    items
                )

            except ValueError:

                pass

            else:

                raise AssertionError(
                    "Request should have been rejected."
                )

            assert snapshot() == before

        with patch.object(
            service,
            "get_connection",
            side_effect=connect
        ), patch.object(
            service,
            "check_inventory_by_product_id",
            side_effect=inventory
        ):

            items = [
                item(100, 2, "action-1"),
                item(200, 3, "action-2")
            ]

            result = service.add_agent_selected_products(
                "CUSTOMER_A",
                items
            )

            assert not result["already_processed"]

            assert snapshot() == (
                [(1, 100, 2), (1, 200, 3)],
                2,
                1
            )

            print("PASS: Atomic multiple medicine addition")

            before = snapshot()

            result = service.add_agent_selected_products(
                "CUSTOMER_A",
                items
            )

            assert result["already_processed"]
            assert snapshot() == before

            print("PASS: Duplicate request prevented")

            expect_rejection(
                "CUSTOMER_A",
                [
                    item(100, 1, "action-3"),
                    item(200, 20, "action-4")
                ]
            )

            print("PASS: Insufficient stock rolls back entire request")

            expect_rejection(
                "CUSTOMER_B",
                items
            )

            print("PASS: Cross-customer action reuse blocked")

            expect_rejection(
                "CUSTOMER_A",
                [
                    item(100, 5, "action-5"),
                    item(100, 5, "action-6")
                ]
            )

            print("PASS: Combined quantity validation")

            expect_rejection(
                "CUSTOMER_A",
                [
                    item(100, 1, "duplicate"),
                    item(200, 1, "duplicate")
                ]
            )

            print("PASS: Duplicate action IDs rejected")

            expect_rejection(
                "CUSTOMER_A",
                [
                    items[0],
                    item(200, 1, "new-action")
                ]
            )

            print("PASS: Partially processed request blocked")

            expect_rejection(
                "CUSTOMER_B",
                [
                    item(100, 1, "new-customer-1"),
                    item(200, 50, "new-customer-2")
                ]
            )

            print("PASS: Failed request does not create empty cart")

            # Simulate database failure during action recording.

            with closing(connect()) as conn, conn:

                conn.execute("""
                    CREATE TRIGGER simulated_failure
                    BEFORE INSERT ON agent_cart_actions
                    WHEN NEW.action_id = 'fail-action'
                    BEGIN
                        SELECT RAISE(
                            ABORT,
                            'Simulated database failure'
                        );
                    END;
                """)

            before = snapshot()

            try:

                service.add_agent_selected_products(
                    "CUSTOMER_A",
                    [
                        item(100, 1, "valid-action"),
                        item(200, 1, "fail-action")
                    ]
                )

            except sqlite3.IntegrityError:

                pass

            else:

                raise AssertionError(
                    "Database failure was expected."
                )

            assert snapshot() == before

            print("PASS: Database failure rolls back all writes")

            with closing(connect()) as conn, conn:

                conn.execute("""
                    UPDATE carts
                    SET status = 'CHECKED_OUT'
                    WHERE cart_id = 1
                """)

            expect_rejection(
                "CUSTOMER_A",
                items
            )

            print("PASS: Retry cannot modify checked-out cart")

    print("\nALL ATOMIC AGENT CART TESTS PASSED")


if __name__ == "__main__":

    run_tests()