import os
import sqlite3
import time

from pathlib import Path
from datetime import date, timedelta
from contextlib import closing
from tempfile import TemporaryDirectory


os.environ["INVENTORY_MODE"] = "DEMO"
os.environ["INVENTORY_WORKER_ENABLED"] = "true"
os.environ["AUTO_RESTOCK_ENABLED"] = "true"
os.environ["INVENTORY_WORKER_INTERVAL"] = "60"

import app.database.db as db


PRODUCT_ID = 9900099
PRODUCT_NAME = "DEMO Restockamine Test Tablet"
CUSTOMER_ID = "SYNTHETIC_RESTOCK_CUSTOMER"


def seed_history():

    with closing(db.get_connection()) as conn:

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            conn.execute("""
                INSERT INTO customers (
                    customer_id, full_name, email,
                    phone, role
                )
                VALUES (?, ?, ?, ?, 'CUSTOMER')
            """, (
                CUSTOMER_ID,
                "Synthetic Restocking Customer",
                "restock-demo@example.invalid",
                "0000000000"
            ))

            conn.execute("""
                INSERT INTO medicines (
                    product_id,
                    product_name,
                    price_inr,
                    price_source,
                    is_active,
                    description
                )
                VALUES (?, ?, 25, 'DEMO', 1, ?)
            """, (
                PRODUCT_ID,
                PRODUCT_NAME,
                "Fictional inventory demonstration product."
            ))

            conn.execute("""
                INSERT INTO inventory (
                    product_id,
                    stock_quantity,
                    inventory_source
                )
                VALUES (?, 5, 'SIMULATED')
            """, (PRODUCT_ID,))

            conn.execute("""
                INSERT INTO prescription_policies (
                    product_id,
                    prescription_required,
                    verification_source
                )
                VALUES (?, 'UNKNOWN', 'SYNTHETIC DEMO')
            """, (PRODUCT_ID,))

            for offset in range(1, 61):

                purchase_date = (
                    date.today() - timedelta(days=offset)
                ).isoformat()

                cart_id = conn.execute("""
                    INSERT INTO carts (
                        customer_id,
                        status,
                        created_at
                    )
                    VALUES (?, 'CHECKED_OUT', ?)
                """, (
                    CUSTOMER_ID,
                    purchase_date
                )).lastrowid

                conn.execute("""
                    INSERT INTO cart_items (
                        cart_id,
                        product_id,
                        quantity
                    )
                    VALUES (?, ?, 2)
                """, (cart_id, PRODUCT_ID))

                order_id = conn.execute("""
                    INSERT INTO orders (
                        cart_id,
                        customer_id,
                        order_status,
                        total_amount,
                        created_at
                    )
                    VALUES (?, ?, 'COMPLETED', 50, ?)
                """, (
                    cart_id,
                    CUSTOMER_ID,
                    purchase_date
                )).lastrowid

                conn.execute("""
                    INSERT INTO order_items (
                        order_id,
                        product_id,
                        product_name,
                        quantity,
                        unit_price
                    )
                    VALUES (?, ?, ?, 2, 25)
                """, (
                    order_id,
                    PRODUCT_ID,
                    PRODUCT_NAME
                ))

                conn.execute("""
                    INSERT INTO payment_transactions (
                        order_id,
                        razorpay_order_id,
                        razorpay_payment_id,
                        amount,
                        currency,
                        payment_status,
                        created_at
                    )
                    VALUES (?, ?, ?, 5000, 'INR', 'SUCCESS', ?)
                """, (
                    order_id,
                    f"synthetic_order_{offset}",
                    f"synthetic_payment_{offset}",
                    purchase_date
                ))

    print("PASS: 60 days of synthetic demand created")
    print("Initial stock: 5 units")


def main():

    original_path = db.DB_PATH

    with TemporaryDirectory(
        prefix="pharmagent-restock-"
    ) as directory:

        demo_path = Path(directory) / "restocking.db"

        # Copy the schema and existing data safely.
        with closing(sqlite3.connect(
            original_path.resolve().as_uri() + "?mode=ro",
            uri=True
        )) as source:

            with closing(sqlite3.connect(demo_path)) as target:
                source.backup(target)

        db.DB_PATH = demo_path

        try:

            from app.config import (
                INVENTORY_MODE,
                INVENTORY_WORKER_ENABLED,
                AUTO_RESTOCK_ENABLED
            )

            assert INVENTORY_MODE == "DEMO"
            assert INVENTORY_WORKER_ENABLED
            assert AUTO_RESTOCK_ENABLED

            from app.services.inventory_demand_service import (
                get_inventory_demand
            )

            from app.workers.inventory_worker import (
                start_inventory_worker,
                stop_inventory_worker
            )

            seed_history()

            with closing(db.get_connection()) as conn:

                demand = get_inventory_demand(conn)

                assert demand[PRODUCT_ID] == [2] * 60

            print("PASS: Database-driven demand verified")

            print("\nStarting autonomous inventory worker...")

            start_inventory_worker()

            try:

                deadline = time.monotonic() + 30

                while time.monotonic() < deadline:

                    with closing(db.get_connection()) as conn:

                        stock = conn.execute("""
                            SELECT stock_quantity
                            FROM inventory
                            WHERE product_id = ?
                        """, (PRODUCT_ID,)).fetchone()[0]

                    if stock == 81:
                        break

                    time.sleep(1)

                else:
                    raise RuntimeError(
                        "Automatic replenishment did not complete."
                    )

            finally:

                stop_inventory_worker()

            with closing(db.get_connection()) as conn:

                proposal = conn.execute("""
                    SELECT *
                    FROM restock_proposals
                    WHERE product_id = ?
                      AND status = 'APPLIED'
                """, (PRODUCT_ID,)).fetchone()

                audit = conn.execute("""
                    SELECT *
                    FROM inventory_adjustments
                    WHERE product_id = ?
                      AND admin_id = 'SYSTEM_INVENTORY_AGENT'
                """, (PRODUCT_ID,)).fetchone()

                assert proposal is not None
                assert proposal["confidence"] == "HIGH"
                assert proposal["proposed_quantity"] == 76

                assert audit is not None
                assert audit["previous_quantity"] == 5
                assert audit["new_quantity"] == 81
                assert "AUTOMATIC" in audit["reason"]

                assert conn.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0] == "ok"

                assert not conn.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall()

                print("\n===== RESTOCK PROPOSAL =====")
                print(dict(proposal))

                print("\n===== INVENTORY AUDIT =====")
                print(dict(audit))

            print("\nPASS: Autonomous restocking successful")
            print("Stock: 5 -> 81")
            print("Units replenished: 76")
            print("Manual approval: NOT REQUIRED")
            print("Database integrity: OK")

        finally:

            db.DB_PATH = original_path

    print("Temporary demonstration database removed.")
    print("Original database preserved.")


if __name__ == "__main__":
    main()