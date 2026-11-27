import csv
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "pharmagent.db"
CSV_PATH = BASE_DIR / "data" / "pharmagent_100_dummy_medicines.csv"

def main():
    if not DB_PATH.exists() or not CSV_PATH.exists():
        raise FileNotFoundError("Database or catalogue CSV is missing.")

    with CSV_PATH.open("r", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 100:
        raise ValueError(f"Expected 100 rows, found {len(rows)}")

    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        existing = cur.execute(
            "SELECT COUNT(*) FROM medicines WHERE product_name LIKE 'DEMO %'"
        ).fetchone()[0]
        if existing:
            raise RuntimeError(
                f"{existing} DEMO products already exist; import cancelled."
            )

        cur.execute("BEGIN")
        ids = []
        for row in rows:
            cur.execute("""
                INSERT INTO medicines (
                    product_name, pzn, price, package_size, description,
                    price_inr, conversion_rate, brand_name, generic_name,
                    active_ingredient, strength, dosage_form, manufacturer,
                    category, country, is_active, price_source
                ) VALUES (?, NULL, NULL, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                row["product_name"], row["package_size"], row["description"],
                float(row["price_inr"]), row["brand_name"], row["generic_name"],
                row["active_ingredient"], row["strength"], row["dosage_form"],
                row["manufacturer"], row["category"], row["country"],
                int(row["is_active"]), row["price_source"]
            ))
            pid = cur.lastrowid
            ids.append(pid)

            cur.execute("""
                INSERT INTO inventory (product_id, stock_quantity, inventory_source)
                VALUES (?, ?, ?)
            """, (pid, int(row["stock_quantity"]), row["inventory_source"]))

            cur.execute("""
                INSERT INTO prescription_policies
                (product_id, prescription_required, verification_source)
                VALUES (?, 'UNKNOWN', 'UNVERIFIED DEMO DATA')
            """, (pid,))

            for alias, kind in (
                (row["generic_name"], "GENERIC"),
                (row["brand_name"], "DEMO_BRAND")
            ):
                cur.execute("""
                    INSERT OR IGNORE INTO medicine_aliases (product_id, alias, alias_type)
                    VALUES (?, ?, ?)
                """, (pid, alias, kind))

        conn.commit()
        print(f"Imported: {len(ids)} products")
        print(f"Product IDs: {min(ids)}–{max(ids)}")
        print("Inventory: 20 units each, SIMULATED")
        print("Prescription status: UNKNOWN")
        print("Prices: synthetic demo INR values")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    main()
