import argparse
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "pharmagent.db"


def seed_demo_inventory():
    parser = argparse.ArgumentParser(
        description="Populate explicitly simulated pharmacy inventory."
    )

    parser.add_argument(
        "--confirm-demo-seed",
        action="store_true",
        help="Confirm that simulated stock will be inserted."
    )

    args = parser.parse_args()

    if not args.confirm_demo_seed:
        print("Operation cancelled.")
        print("Run with --confirm-demo-seed to proceed.")
        return

    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()

        cursor.execute("BEGIN")

        cursor.execute("""
            SELECT product_id
            FROM inventory
            WHERE inventory_source IN ('UNKNOWN', 'SIMULATED')
        """)

        products = cursor.fetchall()

        for (product_id,) in products:
            # Deterministic demo quantity: 5–50 units
            simulated_quantity = 5 + (product_id % 46)

            cursor.execute("""
                UPDATE inventory
                SET stock_quantity = ?,
                    inventory_source = 'SIMULATED',
                    updated_at = CURRENT_TIMESTAMP
                WHERE product_id = ?
                  AND inventory_source IN ('UNKNOWN', 'SIMULATED')
            """, (simulated_quantity, product_id))

        conn.commit()

        print("Demo inventory seeded successfully.")
        print(f"Products updated: {len(products)}")

        cursor.execute("""
            SELECT inventory_source, COUNT(*)
            FROM inventory
            GROUP BY inventory_source
        """)

        print("Inventory distribution:")
        for source, count in cursor.fetchall():
            print(f"{source}: {count}")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    seed_demo_inventory()
