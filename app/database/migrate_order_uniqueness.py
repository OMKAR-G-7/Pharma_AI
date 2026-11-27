import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "pharmagent.db"


def migrate():

    conn = sqlite3.connect(
        DB_PATH,
        timeout=15
    )

    try:
        cursor = conn.cursor()

        cursor.execute("BEGIN IMMEDIATE")

        # Preserve existing historical duplicate orders.
        # Block future duplicate orders for the same cart.
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS
            prevent_duplicate_cart_orders

            BEFORE INSERT ON orders

            WHEN EXISTS (
                SELECT 1
                FROM orders
                WHERE cart_id = NEW.cart_id
            )

            BEGIN
                SELECT RAISE(
                    ABORT,
                    'An order already exists for this cart.'
                );
            END;
        """)

        conn.commit()

        print(
            "PASS: Duplicate cart order protection installed."
        )

    except Exception:

        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    migrate()