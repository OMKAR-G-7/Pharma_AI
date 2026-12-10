import sqlite3
from pathlib import Path
from datetime import datetime


BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "pharmagent.db"

BACKUP_DIR = BASE_DIR / "data" / "backups"


def migrate():

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    backup_path = (
        BACKUP_DIR / f"before_cart_migration_{timestamp}.db"
    )

    conn = sqlite3.connect(DB_PATH, timeout=30)

    conn.row_factory = sqlite3.Row

    try:

        with sqlite3.connect(backup_path) as backup:

            conn.backup(backup)

        print(f"Database backup created: {backup_path}")

        conn.execute("BEGIN IMMEDIATE")

        duplicates = conn.execute("""
            SELECT customer_id
            FROM carts
            WHERE status = 'ACTIVE'
            GROUP BY customer_id
            HAVING COUNT(*) > 1
        """).fetchall()

        for customer in duplicates:

            customer_id = customer["customer_id"]

            carts = conn.execute("""
                SELECT
                    c.cart_id,
                    (
                        SELECT COUNT(*)
                        FROM cart_items ci
                        WHERE ci.cart_id = c.cart_id
                    ) AS item_count
                FROM carts c
                WHERE c.customer_id = ?
                  AND c.status = 'ACTIVE'
                ORDER BY item_count DESC, c.cart_id DESC
            """, (customer_id,)).fetchall()

            keep_cart = carts[0]["cart_id"]

            for cart in carts[1:]:

                if cart["item_count"] > 0:

                    raise RuntimeError(
                        "Multiple non-empty active carts found. "
                        "Manual review required."
                    )

                conn.execute("""
                    UPDATE carts
                    SET status = 'ABANDONED',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE cart_id = ?
                      AND status = 'ACTIVE'
                """, (cart["cart_id"],))

                print(
                    f"Abandoned empty cart: "
                    f"{cart['cart_id']}"
                )

            print(f"Retained active cart: {keep_cart}")

        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
                ux_carts_customer_active
            ON carts(customer_id)
            WHERE status = 'ACTIVE'
        """)

        conn.commit()

        print("Unique active cart constraint created.")
        print("Migration completed successfully.")

    except Exception:

        conn.rollback()

        print("Migration rolled back.")

        raise

    finally:

        conn.close()


if __name__ == "__main__":

    migrate()