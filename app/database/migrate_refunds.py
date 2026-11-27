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
                CREATE TABLE IF NOT EXISTS refunds (

                    refund_id INTEGER PRIMARY KEY AUTOINCREMENT,

                    order_id INTEGER NOT NULL UNIQUE,

                    payment_record_id INTEGER NOT NULL UNIQUE,

                    razorpay_payment_id TEXT NOT NULL,

                    razorpay_refund_id TEXT UNIQUE,

                    amount INTEGER NOT NULL CHECK(amount > 0),

                    currency TEXT NOT NULL DEFAULT 'INR',

                    reason TEXT NOT NULL,

                    refund_status TEXT NOT NULL DEFAULT 'PENDING'
                        CHECK (
                            refund_status IN (
                                'PENDING',
                                'PROCESSING',
                                'INITIATED',
                                'PROCESSED',
                                'FAILED',
                                'RECONCILIATION_REQUIRED'
                            )
                        ),

                    failure_reason TEXT,

                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    processed_at TIMESTAMP,

                    FOREIGN KEY (order_id)
                        REFERENCES orders(order_id),

                    FOREIGN KEY (payment_record_id)
                        REFERENCES payment_transactions(payment_record_id)
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_refund_status
                ON refunds(refund_status)
            """)

        print("Refund migration completed successfully.")

    finally:
        conn.close()


if __name__ == "__main__":
    migrate()