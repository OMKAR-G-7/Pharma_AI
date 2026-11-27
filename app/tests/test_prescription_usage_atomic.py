import sqlite3
from datetime import date, timedelta

from app.services.prescription_usage_service import (
    allocate_prescription_usage
)


def setup_database():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    conn.executescript("""
        CREATE TABLE prescription_submissions (
            submission_id INTEGER PRIMARY KEY,
            customer_id TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            cart_id INTEGER,
            verification_status TEXT NOT NULL,
            reviewed_by TEXT,
            reviewed_at TEXT,
            valid_until TEXT,
            authorized_quantity INTEGER,
            used_quantity INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id TEXT NOT NULL,
            cart_id INTEGER NOT NULL
        );

        CREATE TABLE order_items (
            order_item_id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL
        );

        CREATE TABLE prescription_usage (
            usage_id INTEGER PRIMARY KEY,
            submission_id INTEGER NOT NULL,
            order_item_id INTEGER NOT NULL UNIQUE,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            FOREIGN KEY (submission_id)
                REFERENCES prescription_submissions(submission_id),
            FOREIGN KEY (order_item_id)
                REFERENCES order_items(order_item_id)
        );
    """)

    expiry = (date.today() + timedelta(days=30)).isoformat()

    conn.execute("""
        INSERT INTO prescription_submissions
        (
            submission_id,
            customer_id,
            product_id,
            cart_id,
            verification_status,
            reviewed_by,
            reviewed_at,
            valid_until,
            authorized_quantity,
            used_quantity
        )
        VALUES (
            1, 'CUSTOMER_1', 100, 10,
            'APPROVED', 'PHARMACIST_1',
            CURRENT_TIMESTAMP, ?, 20, 0
        )
    """, (expiry,))

    conn.execute("""
        INSERT INTO orders
        (order_id, customer_id, cart_id)
        VALUES (1, 'CUSTOMER_1', 10)
    """)

    conn.execute("""
        INSERT INTO order_items
        (order_item_id, order_id, product_id, quantity)
        VALUES (1, 1, 100, 5)
    """)

    conn.execute("""
        INSERT INTO order_items
        (order_item_id, order_id, product_id, quantity)
        VALUES (2, 1, 100, 10)
    """)

    conn.execute("""
        INSERT INTO order_items
        (order_item_id, order_id, product_id, quantity)
        VALUES (3, 1, 100, 10)
    """)

    conn.commit()
    return conn


def get_used_quantity(conn):
    return conn.execute("""
        SELECT used_quantity
        FROM prescription_submissions
        WHERE submission_id = 1
    """).fetchone()["used_quantity"]


def test_successful_allocation(conn):
    conn.execute("BEGIN IMMEDIATE")

    result = allocate_prescription_usage(
        conn=conn,
        submission_id=1,
        order_item_id=1,
        requested_quantity=5
    )

    conn.commit()

    assert result["allocated_quantity"] == 5
    assert result["remaining_quantity"] == 15
    assert get_used_quantity(conn) == 5

    print("PASS: Successful allocation")


def test_duplicate_prevention(conn):
    conn.execute("BEGIN IMMEDIATE")

    try:
        allocate_prescription_usage(
            conn=conn,
            submission_id=1,
            order_item_id=1,
            requested_quantity=5
        )

    except ValueError:
        conn.rollback()
        print("PASS: Duplicate allocation blocked")

    else:
        conn.rollback()
        raise AssertionError("Duplicate allocation was allowed.")


def test_insufficient_quantity(conn):
    conn.execute("BEGIN IMMEDIATE")

    try:
        allocate_prescription_usage(
            conn=conn,
            submission_id=1,
            order_item_id=3,
            requested_quantity=10
        )

        # This allocation is currently valid because
        # 15 units remain. Roll back so it does not
        # affect subsequent tests.
        conn.rollback()

        # Allocate 10 units to order item 2.
        conn.execute("BEGIN IMMEDIATE")

        allocate_prescription_usage(
            conn=conn,
            submission_id=1,
            order_item_id=2,
            requested_quantity=10
        )

        conn.commit()

        # Only 5 units remain.
        conn.execute("BEGIN IMMEDIATE")

        try:
            allocate_prescription_usage(
                conn=conn,
                submission_id=1,
                order_item_id=3,
                requested_quantity=10
            )

        except ValueError as error:
            assert "Insufficient" in str(error)
            conn.rollback()
            print("PASS: Insufficient quantity blocked")

        else:
            conn.rollback()
            raise AssertionError(
                "Over-allocation was allowed."
            )

    except Exception:
        conn.rollback()
        raise


def test_customer_mismatch(conn):
    conn.execute("""
        INSERT INTO orders
        (order_id, customer_id, cart_id)
        VALUES (2, 'OTHER_CUSTOMER', 10)
    """)

    conn.execute("""
        INSERT INTO order_items
        (order_item_id, order_id, product_id, quantity)
        VALUES (4, 2, 100, 1)
    """)

    conn.commit()

    conn.execute("BEGIN IMMEDIATE")

    try:
        allocate_prescription_usage(
            conn=conn,
            submission_id=1,
            order_item_id=4,
            requested_quantity=1
        )

    except ValueError as error:
        assert "customer mismatch" in str(error).lower()
        conn.rollback()
        print("PASS: Customer mismatch blocked")

    else:
        conn.rollback()
        raise AssertionError(
            "Customer mismatch was allowed."
        )


def test_rollback(conn):
    before = get_used_quantity(conn)

    conn.execute("BEGIN IMMEDIATE")

    conn.execute("""
        INSERT INTO orders
        (order_id, customer_id, cart_id)
        VALUES (3, 'CUSTOMER_1', 10)
    """)

    conn.execute("""
        INSERT INTO order_items
        (order_item_id, order_id, product_id, quantity)
        VALUES (5, 3, 100, 2)
    """)

    allocate_prescription_usage(
        conn=conn,
        submission_id=1,
        order_item_id=5,
        requested_quantity=2
    )

    conn.rollback()

    assert get_used_quantity(conn) == before

    usage = conn.execute("""
        SELECT *
        FROM prescription_usage
        WHERE order_item_id = 5
    """).fetchone()

    assert usage is None

    print("PASS: Transaction rollback")


if __name__ == "__main__":

    print("\n===== ATOMIC PRESCRIPTION USAGE TEST =====")

    conn = setup_database()

    try:
        test_successful_allocation(conn)
        test_duplicate_prevention(conn)
        test_insufficient_quantity(conn)
        test_customer_mismatch(conn)
        test_rollback(conn)

        print(
            "\nATOMIC PRESCRIPTION USAGE TEST PASSED"
        )

    finally:
        conn.close()