import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "pharmagent.db"

conn = sqlite3.connect(DB_PATH)

try:
    cursor = conn.cursor()

    cursor.execute("BEGIN")

    original_count = cursor.execute(
        "SELECT COUNT(*) FROM purchase_history"
    ).fetchone()[0]

    backup_count = cursor.execute(
        "SELECT COUNT(*) FROM purchase_history_backup"
    ).fetchone()[0]

    if backup_count != original_count:
        raise RuntimeError("Backup verification failed. Aborting.")

    unique_count = cursor.execute("""
        SELECT COUNT(*)
        FROM (
            SELECT DISTINCT
                patient_id,
                patient_age,
                patient_gender,
                purchase_date,
                product_name,
                quantity,
                total_price,
                dosage_frequency,
                prescription_required
            FROM purchase_history
        )
    """).fetchone()[0]

    cursor.execute("""
        DELETE FROM purchase_history
        WHERE id NOT IN (
            SELECT MIN(id)
            FROM purchase_history
            GROUP BY
                patient_id,
                patient_age,
                patient_gender,
                purchase_date,
                product_name,
                quantity,
                total_price,
                dosage_frequency,
                prescription_required
        )
    """)

    final_count = cursor.execute(
        "SELECT COUNT(*) FROM purchase_history"
    ).fetchone()[0]

    if final_count != unique_count:
        raise RuntimeError("Deduplication verification failed.")

    conn.commit()

    print("Deduplication successful.")
    print("Original records:", original_count)
    print("Unique records:", unique_count)
    print("Final records:", final_count)
    print("Archived records:", backup_count)

except Exception:
    conn.rollback()
    raise

finally:
    conn.close()