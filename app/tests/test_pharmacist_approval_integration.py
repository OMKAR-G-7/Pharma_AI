import sqlite3
import tempfile

from pathlib import Path
from datetime import date, timedelta
from contextlib import closing
from unittest.mock import patch

from app.services import prescription_submission_service as service


CUSTOMER_ID = "TEST_CUSTOMER"
PHARMACIST_ID = "TEST_PHARMACIST"
PRODUCT_ID = 100


def setup_database(db_path):

    with closing(sqlite3.connect(db_path)) as conn:

        conn.executescript("""
            CREATE TABLE prescription_submissions (
                submission_id INTEGER PRIMARY KEY,
                customer_id TEXT NOT NULL,
                product_id INTEGER NOT NULL,
                cart_id INTEGER,
                file_path TEXT NOT NULL,
                verification_status TEXT NOT NULL,
                reviewed_by TEXT,
                review_notes TEXT,
                submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                reviewed_at TIMESTAMP,
                valid_until DATE,
                authorized_quantity INTEGER,
                used_quantity INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE orders (
                order_id INTEGER PRIMARY KEY,
                customer_id TEXT NOT NULL,
                order_status TEXT NOT NULL,
                total_amount REAL NOT NULL
            );

            CREATE TABLE order_prescriptions (
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                submission_id INTEGER NOT NULL
            );

            CREATE TABLE payment_transactions (
                payment_record_id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL,
                razorpay_payment_id TEXT,
                amount INTEGER NOT NULL,
                currency TEXT NOT NULL,
                payment_status TEXT NOT NULL
            );

            CREATE TABLE refunds (
                refund_id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL UNIQUE,
                payment_record_id INTEGER NOT NULL UNIQUE,
                razorpay_payment_id TEXT NOT NULL,
                amount INTEGER NOT NULL,
                currency TEXT NOT NULL,
                reason TEXT NOT NULL,
                refund_status TEXT NOT NULL
            );

            CREATE TABLE notifications (
                notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_key TEXT NOT NULL UNIQUE,
                customer_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                order_id INTEGER,
                submission_id INTEGER,
                notification_status TEXT DEFAULT 'PENDING'
            );
        """)

        for item_id in range(1, 5):

            conn.execute("""
                INSERT INTO prescription_submissions (
                    submission_id,
                    customer_id,
                    product_id,
                    file_path,
                    verification_status
                )
                VALUES (?, ?, ?, ?, 'SUBMITTED')
            """, (
                item_id,
                CUSTOMER_ID,
                PRODUCT_ID,
                "test-prescription.pdf"
            ))

            conn.execute("""
                INSERT INTO orders
                VALUES (
                    ?, ?,
                    'PENDING_PRESCRIPTION_REVIEW',
                    100.0
                )
            """, (item_id, CUSTOMER_ID))

            conn.execute("""
                INSERT INTO order_prescriptions
                VALUES (?, ?, ?)
            """, (
                item_id,
                PRODUCT_ID,
                item_id
            ))

            conn.execute("""
                INSERT INTO payment_transactions
                VALUES (?, ?, ?, ?, 'INR', ?)
            """, (
                item_id,
                item_id,
                f"pay_test_{item_id}",
                9999 if item_id == 4 else 10000,
                "PENDING" if item_id == 3 else "SUCCESS"
            ))

        conn.commit()


def approve(submission_id):

    return service.review_prescription(
        submission_id=submission_id,
        reviewer_id=PHARMACIST_ID,
        decision="APPROVED",
        review_notes="Automated integration test.",
        valid_until=(
            date.today() + timedelta(days=30)
        ).isoformat(),
        authorized_quantity=5
    )


def reject(submission_id):

    return service.review_prescription(
        submission_id=submission_id,
        reviewer_id=PHARMACIST_ID,
        decision="REJECTED",
        review_notes="Automated rejection test."
    )


def get_order_status(db_path, order_id):

    with closing(sqlite3.connect(db_path)) as conn:

        return conn.execute("""
            SELECT order_status
            FROM orders
            WHERE order_id = ?
        """, (order_id,)).fetchone()[0]


def run_tests():

    with tempfile.TemporaryDirectory() as directory:

        db_path = Path(directory) / "lifecycle_test.db"

        setup_database(db_path)

        with (
            patch.object(service, "DB_PATH", db_path),
            patch.object(
                service,
                "get_customer_role",
                return_value="PHARMACIST"
            )
        ):

            # TEST 1: Approve a successfully paid order.

            result = approve(1)

            submission = result["submission"]

            assert result["success"] is True

            assert submission["verification_status"] == "APPROVED"

            assert submission["reviewed_by"] == PHARMACIST_ID

            assert submission["authorized_quantity"] == 5

            assert submission["used_quantity"] == 0

            assert submission["reviewed_at"] is not None

            print("PASS: Prescription authorization recorded")

            assert get_order_status(db_path, 1) == (
                "READY_FOR_FULFILLMENT"
            )

            print("PASS: Paid approved order released for fulfillment")

            # TEST 2: Reject a successfully paid order.

            result = reject(2)

            assert result["success"] is True

            assert result["submission"]["verification_status"] == (
                "REJECTED"
            )

            assert len(result["queued_refunds"]) == 1

            assert get_order_status(db_path, 2) == "REFUND_PENDING"

            print("PASS: Rejected paid order queued for refund")

            # TEST 3: Approval cannot release an unpaid order.

            approve(3)

            assert get_order_status(db_path, 3) == (
                "PENDING_PRESCRIPTION_REVIEW"
            )

            print("PASS: Unpaid order cannot enter fulfillment")

            # TEST 4: Incorrect payment amount blocks fulfillment.

            approve(4)

            assert get_order_status(db_path, 4) == (
                "PENDING_PRESCRIPTION_REVIEW"
            )

            print("PASS: Incorrect payment amount blocks fulfillment")

            # TEST 5: Duplicate prescription review.

            try:
                approve(1)

            except ValueError:
                print("PASS: Duplicate prescription review blocked")

            else:
                raise AssertionError(
                    "Duplicate prescription approval accepted"
                )

            # TEST 6: Duplicate refund prevention.

            try:
                reject(2)

            except ValueError:
                print("PASS: Duplicate rejection blocked")

            else:
                raise AssertionError(
                    "Duplicate prescription rejection accepted"
                )

            # TEST 7: Unauthorized reviewer.

            with patch.object(
                service,
                "get_customer_role",
                return_value="CUSTOMER"
            ):

                try:
                    approve(1)

                except ValueError as error:

                    assert "pharmacist" in str(error).lower()

                    print("PASS: Unauthorized reviewer blocked")

                else:
                    raise AssertionError(
                        "Unauthorized reviewer accepted"
                    )

        # TEST 8: Verify refund and notification records.

        with closing(sqlite3.connect(db_path)) as conn:

            refund = conn.execute("""
                SELECT order_id, amount, refund_status
                FROM refunds
            """).fetchall()

            assert refund == [(2, 10000, "PENDING")]

            print("PASS: Exactly one full refund queued")

            notifications = dict(conn.execute("""
                SELECT event_type, COUNT(*)
                FROM notifications
                GROUP BY event_type
            """).fetchall())

            assert notifications == {
                "PRESCRIPTION_APPROVED": 3,
                "PRESCRIPTION_REJECTED": 1
            }, notifications

            print("PASS: Prescription notifications queued correctly")

    print("\nALL PRESCRIPTION LIFECYCLE TESTS PASSED")


if __name__ == "__main__":

    run_tests()