from contextlib import closing
import base64
import json
import os
import shutil
import sqlite3
import tempfile
import uuid

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner

from app.main import app
from app.services import payment_init_audit_service


# ============================================================
# DATABASE CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

REAL_DB_PATH = PROJECT_ROOT / "data" / "pharmagent.db"


def create_authenticated_client(customer_id: str):
    """
    Create a FastAPI TestClient with a signed customer session.
    """

    client = TestClient(app)

    secret_key = os.getenv(
        "SESSION_SECRET",
        "local-development-secret-change-before-deployment"
    )

    session_data = base64.b64encode(
        json.dumps({
            "customer_id": customer_id
        }).encode("utf-8")
    ).decode("ascii")

    signer = TimestampSigner(secret_key)

    signed_session = signer.sign(
        session_data.encode("ascii")
    ).decode("ascii")

    # Explicit cookie domain/path to match TestClient requests.
    client.cookies.set(
        "session",
        signed_session,
        path="/"
    )

    return client


# ============================================================
# TEST DATABASE SETUP
# ============================================================

def create_test_database(temp_dir: str):

    test_db_path = Path(temp_dir) / "pharmagent_test.db"

    # Copy database into temporary test directory.
    # SQLite backup API creates a consistent snapshot.
    with closing(sqlite3.connect(REAL_DB_PATH)) as source:
        with closing(sqlite3.connect(test_db_path)) as destination:
            source.backup(destination)

    return test_db_path


def create_test_order(db_path: Path):

    customer_id = "TEST_AUDIT_" + uuid.uuid4().hex[:10]

    razorpay_order_id = (
        "order_test_" + uuid.uuid4().hex[:12]
    )

    conn = sqlite3.connect(db_path)

    try:

        conn.execute("PRAGMA foreign_keys = ON")

        # ----------------------------------------------------
        # Create test customer
        # ----------------------------------------------------

        conn.execute("""
            INSERT INTO customers (
                customer_id,
                full_name,
                email,
                phone,
                address,
                role
            )
            VALUES (?, ?, ?, ?, ?, 'CUSTOMER')
        """, (
            customer_id,
            "Payment Audit Test Customer",
            f"{customer_id.lower()}@example.com",
            "9" + str(uuid.uuid4().int)[:9],
            "Demo Test Address, Nashik, Maharashtra, 422001"
        ))

        # ----------------------------------------------------
        # Create test cart
        # ----------------------------------------------------

        conn.execute("""
            INSERT INTO carts (
                customer_id,
                status
            )
            VALUES (?, 'CHECKED_OUT')
        """, (
            customer_id,
        ))

        cart_id = conn.execute(
            "SELECT last_insert_rowid()"
        ).fetchone()[0]

        # ----------------------------------------------------
        # Create test order
        # ----------------------------------------------------

        conn.execute("""
            INSERT INTO orders (
                cart_id,
                customer_id,
                order_status,
                total_amount
            )
            VALUES (?, ?, 'PENDING', 100.00)
        """, (
            cart_id,
            customer_id
        ))

        order_id = conn.execute(
            "SELECT last_insert_rowid()"
        ).fetchone()[0]

        product_id = 1435155

        # Simulated policy applies only to this temporary test database.

        conn.execute(
            '''
            UPDATE prescription_policies
            SET prescription_required = 'FALSE',
                verification_source = 'DEMO_TEST_DATA'
            WHERE product_id = ?
            ''',
            (product_id,)
        )

        policy = conn.execute(
            '''
            SELECT prescription_required
            FROM prescription_policies
            WHERE product_id = ?
            ''',
            (product_id,)
        ).fetchone()

        assert policy == ('FALSE',)

        conn.execute(
            '''
            INSERT INTO order_items (
                order_id,
                product_id,
                product_name,
                quantity,
                unit_price
            )
            VALUES (?, ?, ?, ?, ?)
            ''',
            (
                order_id,
                product_id,
                "DEMO Paracetamol 500 mg Tablet",
                2,
                50.00
            )
        )

        conn.commit()

        return {
            "customer_id": customer_id,
            "cart_id": cart_id,
            "order_id": order_id,
            "razorpay_order_id": razorpay_order_id
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# ============================================================
# MAIN INTEGRATION TEST
# ============================================================

def run_tests():

    assert REAL_DB_PATH.exists(), (
        f"Development database not found: {REAL_DB_PATH}"
    )

    with tempfile.TemporaryDirectory() as temp_dir:

        test_db_path = create_test_database(temp_dir)

        test_data = create_test_order(test_db_path)

        customer_id = test_data["customer_id"]
        cart_id = test_data["cart_id"]
        order_id = test_data["order_id"]

        razorpay_order_id = test_data["razorpay_order_id"]

        # ----------------------------------------------------
        # Authentication
        # ----------------------------------------------------

        client = create_authenticated_client(customer_id)

        # ----------------------------------------------------
        # Simulate failure only when marking LOCAL_SAVED.
        # EXTERNAL_CREATED should succeed.
        # ----------------------------------------------------

        original_update_payment_audit = (
            payment_init_audit_service.update_payment_audit
        )

        def simulated_audit_failure(*args, **kwargs):

            if kwargs.get("status") == "LOCAL_SAVED":

                raise RuntimeError(
                    "Simulated final audit update failure"
                )

            return original_update_payment_audit(
                *args,
                **kwargs
            )

        # ----------------------------------------------------
        # Redirect database operations to test database.
        #
        # app.main uses sqlite3.connect directly.
        # We patch only its payment database path.
        # ----------------------------------------------------

        original_connect = sqlite3.connect

        def test_database_connect(database, *args, **kwargs):

            database_path = os.path.normcase(
                os.path.abspath(os.fspath(database))
            )

            production_path = os.path.normcase(
                os.path.abspath(os.fspath(REAL_DB_PATH))
            )

            if database_path == production_path:

                database = str(test_db_path)

            return original_connect(
                database,
                *args,
                **kwargs
            )
        # ----------------------------------------------------
        # Execute payment initialization
        # ----------------------------------------------------

        with (
            patch(
                "app.main.inspect_payment_recovery",
                return_value={"decision": "NO_ORDER"}
            ),

            patch(
                "app.main.create_order_from_cart",
                return_value={
                    "order_id": order_id,
                    "total_amount": 100.00
                }
            ),

            patch(
                "app.main.create_razorpay_order",
                return_value={
                    "razorpay_order_id": razorpay_order_id,
                    "amount": 10000,
                    "currency": "INR",
                    "key_id": "rzp_test_mock"
                }
            ) as mock_razorpay,

                        patch(
                "app.main.start_payment_audit",
                side_effect=lambda **kwargs: start_audit_in_test_db(
                    test_db_path,
                    **kwargs
                )
            ),

            patch(
                "app.services.payment_init_audit_service.DB_PATH",
                test_db_path
            ),

            patch(
                "app.main.update_payment_audit",
                side_effect=simulated_audit_failure
            ),

            patch(
                "app.main.sqlite3.connect",
                side_effect=test_database_connect
            )
        ):

            response = client.post(
                "/payments/create",
                json={
                    "cart_id": cart_id,
                    "customer_id": customer_id,
                    "checkout_snapshot": {
                        "cart_id": cart_id,
                        "items": [
                            [1435155, 2, "50.00"]
                        ],
                        "total_amount": "100.00"
                    }
                }
            )

        # ----------------------------------------------------
        # Verify HTTP response
        # ----------------------------------------------------

        assert response.status_code == 503, (
            f"Expected HTTP 503, got: {response.text}"
        )

        print("PASS: Final audit failure returned HTTP 503")

        # ----------------------------------------------------
        # Verify order remains PENDING
        # ----------------------------------------------------

        conn = original_connect(test_db_path)

        try:

            order = conn.execute("""
                SELECT order_status
                FROM orders
                WHERE order_id = ?
            """, (
                order_id,
            )).fetchone()

            assert order is not None

            assert order[0] == "PENDING", (
                f"Unexpected order status: {order[0]}"
            )

            print("PASS: Order remains PENDING")

            # ------------------------------------------------
            # Verify payment transaction preserved
            # ------------------------------------------------

            payment = conn.execute("""
                SELECT
                    razorpay_order_id,
                    payment_status,
                    amount,
                    currency
                FROM payment_transactions
                WHERE order_id = ?
            """, (
                order_id,
            )).fetchone()

            assert payment is not None, (
                "Payment transaction was not saved."
            )

            assert payment[0] == razorpay_order_id
            assert payment[1] == "PENDING"
            assert payment[2] == 10000
            assert payment[3] == "INR"

            print("PASS: Payment transaction preserved")

            # ------------------------------------------------
            # Verify audit remains EXTERNAL_CREATED
            # ------------------------------------------------

            audit = conn.execute("""
                SELECT
                    status,
                    razorpay_order_id
                FROM payment_init_audit
                WHERE order_id = ?
                ORDER BY audit_id DESC
                LIMIT 1
            """, (
                order_id,
            )).fetchone()

            assert audit is not None

            print("Actual payment audit:", audit)

            assert audit[0] == "RECONCILIATION_REQUIRED", (
                f"Unexpected payment audit status: {audit}"
            )
            assert audit[1] == razorpay_order_id

            print(
                "PASS: External Razorpay order remains recorded"
            )

            # ------------------------------------------------
            # Verify no duplicate payment transaction
            # ------------------------------------------------

            payment_count = conn.execute("""
                SELECT COUNT(*)
                FROM payment_transactions
                WHERE order_id = ?
            """, (
                order_id,
            )).fetchone()[0]

            assert payment_count == 1

            print("PASS: No duplicate payment transaction")

            mock_razorpay.assert_called_once()

            print("PASS: Razorpay initialization called once")

        finally:
            conn.close()

        print(
            "\nPAYMENT AUDIT FAILURE INTEGRATION TEST PASSED"
        )


# ============================================================
# TEST AUDIT INSERTION
# ============================================================

def start_audit_in_test_db(
    db_path: Path,
    order_id: int,
    customer_id: str
):

    conn = sqlite3.connect(db_path)

    try:

        cursor = conn.execute("""
            INSERT INTO payment_init_audit (
                order_id,
                customer_id,
                status
            )
            VALUES (?, ?, 'INITIATED')
        """, (
            order_id,
            customer_id
        ))

        audit_id = cursor.lastrowid

        conn.commit()

        return audit_id

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    run_tests()