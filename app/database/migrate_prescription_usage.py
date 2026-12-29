from app.database.db import get_connection


def migrate():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS prescription_usage (
                usage_id INTEGER PRIMARY KEY AUTOINCREMENT,

                submission_id INTEGER NOT NULL,
                order_item_id INTEGER NOT NULL,

                quantity INTEGER NOT NULL
                    CHECK (quantity > 0),

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (submission_id)
                    REFERENCES prescription_submissions(submission_id),

                FOREIGN KEY (order_item_id)
                    REFERENCES order_items(order_item_id),

                UNIQUE(order_item_id)
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS
                idx_prescription_usage_submission
            ON prescription_usage(submission_id)
        """)

        conn.commit()

    print("Prescription usage migration completed.")


if __name__ == "__main__":
    migrate()