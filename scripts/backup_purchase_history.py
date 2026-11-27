import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "pharmagent.db"

conn = sqlite3.connect(DB_PATH)

try:
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS purchase_history_backup AS
        SELECT * FROM purchase_history
        WHERE 0
    """)

    cursor.execute("""
        INSERT INTO purchase_history_backup
        SELECT * FROM purchase_history
    """)

    conn.commit()

    original_count = cursor.execute(
        "SELECT COUNT(*) FROM purchase_history"
    ).fetchone()[0]

    backup_count = cursor.execute(
        "SELECT COUNT(*) FROM purchase_history_backup"
    ).fetchone()[0]

    print("Original records:", original_count)
    print("Backup records:", backup_count)

finally:
    conn.close()