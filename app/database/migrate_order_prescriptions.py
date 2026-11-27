import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH = BASE_DIR / "data" / "pharmagent.db"


def migrate():

    conn = sqlite3.connect(DB_PATH)

    try:
        conn.execute("PRAGMA foreign_keys = ON")

        with conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS order_prescriptions (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    order_id INTEGER NOT NULL,

                    product_id INTEGER NOT NULL,

                    submission_id INTEGER NOT NULL,

                    created_at TIMESTAMP
                        DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (order_id)
                        REFERENCES orders(order_id),

                    FOREIGN KEY (submission_id)
                        REFERENCES prescription_submissions(submission_id),

                    UNIQUE(order_id, product_id)
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_order_prescriptions_submission
                ON order_prescriptions(submission_id)
            """)

        print("Order prescription migration completed.")

    finally:
        conn.close()


if __name__ == "__main__":
    migrate()