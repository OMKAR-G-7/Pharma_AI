import sqlite3
from pathlib import Path

DB_PATH = Path("data/pharmagent.db")

PRODUCT_NAME = "DEMO Prescription Medicine 250 mg Tablet"

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
conn.execute("PRAGMA foreign_keys = ON")

try:
    with conn:
        cursor = conn.cursor()

        # Reuse existing demo medicine if already created.
        cursor.execute("""
            SELECT product_id
            FROM medicines
            WHERE product_name = ?
        """, (PRODUCT_NAME,))

        existing = cursor.fetchone()

        if existing:
            product_id = existing["product_id"]
            print("Existing demo medicine found.")
        else:
            cursor.execute("""
                INSERT INTO medicines (
                    product_name,
                    price_inr,
                    price,
                    package_size,
                    description,
                    category,
                    country,
                    is_active,
                    price_source
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                PRODUCT_NAME,
                50.0,
                50.0,
                "10 tablets",
                "Synthetic product for prescription workflow testing only.",
                "DEMO_TEST",
                "IN",
                1,
                "DEMO_TEST_DATA"
            ))

            product_id = cursor.lastrowid

            print("Demo medicine created.")

        # Configure synthetic prescription policy.
        cursor.execute("""
            INSERT INTO prescription_policies (
                product_id,
                prescription_required,
                verification_source,
                last_verified
            )
            VALUES (?, 'TRUE', 'DEMO_TEST_DATA', CURRENT_TIMESTAMP)
            ON CONFLICT(product_id)
            DO UPDATE SET
                prescription_required = 'TRUE',
                verification_source = 'DEMO_TEST_DATA',
                last_verified = CURRENT_TIMESTAMP
        """, (product_id,))

        print("Product ID:", product_id)
        print("Prescription required: TRUE")
        print("Verification source: DEMO_TEST_DATA")

finally:
    conn.close()