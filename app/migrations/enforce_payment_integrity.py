import sqlite3

from pathlib import Path
from datetime import datetime
from contextlib import closing


BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "pharmagent.db"

BACKUP_DIR = BASE_DIR / "data" / "backups"


def migrate():

    if not DB_PATH.exists():
        raise FileNotFoundError(DB_PATH)

    BACKUP_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    backup_path = BACKUP_DIR / (
        "before_payment_integrity_"
        + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        + ".db"
    )

    with closing(
        sqlite3.connect(DB_PATH, timeout=15)
    ) as conn:

        conn.row_factory = sqlite3.Row

        conn.execute("PRAGMA foreign_keys = ON")

        with closing(
            sqlite3.connect(backup_path)
        ) as backup:

            conn.backup(backup)

        print("Backup created:", backup_path)

        try:

            conn.execute("BEGIN IMMEDIATE")

            # =========================================
            # 1. Preserve historical order records
            # =========================================

            original_order_count = conn.execute("""
                SELECT COUNT(*)
                FROM orders
            """).fetchone()[0]

            # =========================================
            # 2. Detect duplicate non-failed orders
            # =========================================

            duplicate_orders = conn.execute("""
                SELECT cart_id, COUNT(*) AS order_count
                FROM orders
                WHERE order_status <> 'PAYMENT_INIT_FAILED'
                GROUP BY cart_id
                HAVING COUNT(*) > 1
            """).fetchall()

            if duplicate_orders:

                raise RuntimeError(
                    "Duplicate non-failed orders: "
                    f"{[dict(row) for row in duplicate_orders]}"
                )

            # =========================================
            # 3. Detect duplicate captured payments
            # =========================================

            duplicate_payments = conn.execute("""
                SELECT order_id, COUNT(*) AS payment_count
                FROM payment_transactions
                WHERE payment_status IN (
                    'SUCCESS',
                    'REFUNDED'
                )
                GROUP BY order_id
                HAVING COUNT(*) > 1
            """).fetchall()

            if duplicate_payments:

                raise RuntimeError(
                    "Duplicate captured payments: "
                    f"{[dict(row) for row in duplicate_payments]}"
                )

            # =========================================
            # 4. Check failed orders with payments
            # =========================================

            failed_orders_with_payments = conn.execute("""
                SELECT
                    o.order_id,
                    p.payment_status
                FROM orders o
                JOIN payment_transactions p
                    ON p.order_id = o.order_id
                WHERE o.order_status = 'PAYMENT_INIT_FAILED'
            """).fetchall()

            if failed_orders_with_payments:

                raise RuntimeError(
                    "Failed orders contain payment records: "
                    f"{[dict(row) for row in failed_orders_with_payments]}"
                )

            # =========================================
            # 5. Identify unresolved historical attempts
            # =========================================

            unresolved_attempts = conn.execute("""
                SELECT
                    o.order_id,
                    o.cart_id,
                    o.customer_id,
                    c.status AS cart_status,
                    a.audit_id,
                    a.status AS audit_status,
                    a.razorpay_order_id
                FROM orders o
                JOIN carts c
                    ON c.cart_id = o.cart_id
                JOIN payment_init_audit a
                    ON a.order_id = o.order_id
                WHERE o.order_status = 'PAYMENT_INIT_FAILED'
                AND (
                    a.status <> 'FAILED'
                    OR a.razorpay_order_id IS NOT NULL
                )
            """).fetchall()

            # =========================================
            # 6. Create reconciliation hold table
            # =========================================

            conn.execute("""
                CREATE TABLE IF NOT EXISTS
                    payment_reconciliation_holds (

                    cart_id INTEGER PRIMARY KEY,

                    order_id INTEGER NOT NULL,

                    reason TEXT NOT NULL,

                    created_at TIMESTAMP
                        DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (cart_id)
                        REFERENCES carts(cart_id),

                    FOREIGN KEY (order_id)
                        REFERENCES orders(order_id)
                )
            """)

            # =========================================
            # 7. Isolate unresolved historical carts
            # =========================================

            for row in unresolved_attempts:

                if row["cart_status"] != "CHECKED_OUT":

                    raise RuntimeError(
                        "Unresolved payment has an unlocked cart: "
                        f"{row['cart_id']}"
                    )

                conn.execute("""
                    INSERT INTO payment_reconciliation_holds (
                        cart_id,
                        order_id,
                        reason
                    )
                    VALUES (?, ?, ?)
                    ON CONFLICT(cart_id) DO NOTHING
                """, (
                    row["cart_id"],
                    row["order_id"],
                    "Historical payment initialization "
                    "requires Razorpay reconciliation."
                ))

                conn.execute("""
                    UPDATE payment_init_audit
                    SET
                        status = 'RECONCILIATION_REQUIRED',
                        error_message = COALESCE(
                            error_message,
                            'Historical payment initialization '
                            || 'outcome could not be verified.'
                        ),
                        updated_at = CURRENT_TIMESTAMP
                    WHERE audit_id = ?
                      AND status = 'INITIATED'
                """, (row["audit_id"],))

                print(
                    "REVIEW REQUIRED:",
                    "Order", row["order_id"],
                    "| Cart", row["cart_id"]
                )

            # =========================================
            # 8. Prevent new orders for held carts
            # =========================================

            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS
                    trg_block_held_cart_order

                BEFORE INSERT ON orders

                WHEN EXISTS (
                    SELECT 1
                    FROM payment_reconciliation_holds
                    WHERE cart_id = NEW.cart_id
                )

                BEGIN

                    SELECT RAISE(
                        ABORT,
                        'Cart requires payment reconciliation'
                    );

                END
            """)

            # =========================================
            # 9. Prevent reopening held carts
            # =========================================

            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS
                    trg_block_held_cart_reactivation

                BEFORE UPDATE OF status ON carts

                WHEN NEW.status = 'ACTIVE'

                AND EXISTS (
                    SELECT 1
                    FROM payment_reconciliation_holds
                    WHERE cart_id = NEW.cart_id
                )

                BEGIN

                    SELECT RAISE(
                        ABORT,
                        'Cart requires payment reconciliation'
                    );

                END
            """)

            # =========================================
            # 10. Enforce unique non-failed orders
            # =========================================

            conn.execute("""
                DROP INDEX IF EXISTS ux_orders_cart_id
            """)

            conn.execute("""
                CREATE UNIQUE INDEX ux_orders_cart_id
                ON orders(cart_id)
                WHERE order_status <> 'PAYMENT_INIT_FAILED'
            """)

            # =========================================
            # 11. Enforce unique captured payments
            # =========================================

            conn.execute("""
                DROP INDEX IF EXISTS ux_payment_order_captured
            """)

            conn.execute("""
                CREATE UNIQUE INDEX ux_payment_order_captured
                ON payment_transactions(order_id)
                WHERE payment_status IN (
                    'SUCCESS',
                    'REFUNDED'
                )
            """)

            # =========================================
            # 12. Verify historical records
            # =========================================

            current_order_count = conn.execute("""
                SELECT COUNT(*)
                FROM orders
            """).fetchone()[0]

            if current_order_count != original_order_count:

                raise RuntimeError(
                    "Historical order preservation failed."
                )

            hold_count = conn.execute("""
                SELECT COUNT(*)
                FROM payment_reconciliation_holds
            """).fetchone()[0]

            conn.commit()

            print()
            print("PASS: Unique non-failed order per cart")
            print("PASS: Unique captured payment per order")
            print("PASS: Historical orders preserved")
            print("PASS: Held carts protected against new orders")
            print("PASS: Held carts cannot be reactivated")
            print("Orders preserved:", current_order_count)
            print("Carts requiring reconciliation:", hold_count)
            print()
            print("Payment integrity migration completed.")

        except Exception:

            conn.rollback()

            print()
            print("Migration rolled back.")
            print("Existing transaction records preserved.")
            print("Backup available:", backup_path)

            raise


if __name__ == "__main__":

    migrate()