import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "pharmagent.db"

EUR_TO_INR = 90.0

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Check existing columns
cursor.execute("PRAGMA table_info(medicines)")
columns = [row[1] for row in cursor.fetchall()]

# Add INR price column
if "price_inr" not in columns:
    cursor.execute("""
        ALTER TABLE medicines
        ADD COLUMN price_inr REAL
    """)

# Store conversion rate
if "conversion_rate" not in columns:
    cursor.execute("""
        ALTER TABLE medicines
        ADD COLUMN conversion_rate REAL
    """)

# Convert only products not previously converted
cursor.execute("""
    UPDATE medicines
    SET
        price_inr = ROUND(price * ?, 2),
        conversion_rate = ?
    WHERE price_inr IS NULL
""", (EUR_TO_INR, EUR_TO_INR))

conn.commit()

# Display results
cursor.execute("""
    SELECT
        product_id,
        product_name,
        price AS price_eur,
        price_inr,
        conversion_rate
    FROM medicines
    LIMIT 10
""")

print("\nPRODUCT PRICE CONVERSION")
print("========================")

for row in cursor.fetchall():
    print(row)

conn.close()

print("\nConversion completed successfully!")