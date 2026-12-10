import sqlite3
from pathlib import Path
from app.services.auth_service import hash_password

BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH = BASE_DIR / "data" / "pharmagent.db"


def create_customer(data):

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        password_hash = hash_password(data.password)

        cursor.execute("""
            INSERT INTO customers (
                customer_id,
                full_name,
                email,
                phone,
                address,
                password_hash
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            data.customer_id,
            data.full_name.strip(),
            str(data.email).strip().lower(),
            data.phone.strip(),
            data.address,
            password_hash
        ))

        conn.commit()

        return {
            "message": "Customer registered successfully",
            "customer_id": data.customer_id
        }

    except sqlite3.IntegrityError as error:

        conn.rollback()

        if "email" in str(error).lower():
            raise ValueError("Email address is already registered.")

        if "customer_id" in str(error).lower():
            raise ValueError("Customer ID already exists.")

        raise ValueError(f"Database integrity error: {error}")

    finally:
        conn.close()


def get_customer(customer_id):

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT *
            FROM customers
            WHERE customer_id = ?
        """, (customer_id,))

        customer = cursor.fetchone()

        return dict(customer) if customer else None

    finally:
        conn.close()

def update_customer_address(customer_id: str, address: str):

    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE customers
            SET address = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE customer_id = ?
        """, (address.strip(), customer_id))

        if cursor.rowcount == 0:
            raise ValueError("Customer not found.")

        conn.commit()

        return {
            "message": "Address updated successfully.",
            "customer_id": customer_id,
            "address": address.strip()
        }

    finally:
        conn.close()