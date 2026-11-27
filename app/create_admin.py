from uuid import uuid4
from getpass import getpass
from contextlib import closing

from app.database.db import get_connection
from app.services.auth_service import hash_password


def create_admin():

    email = input("Admin email: ").strip().lower()
    password = getpass("Admin password: ")
    confirm = getpass("Confirm password: ")

    if not email or "@" not in email:
        raise ValueError("Invalid email.")

    if len(password) < 12:
        raise ValueError(
            "Password must contain at least 12 characters."
        )

    if password != confirm:
        raise ValueError("Passwords do not match.")

    admin_id = "ADM" + uuid4().hex[:16]

    with closing(get_connection()) as conn:

        with conn:

            existing = conn.execute("""
                SELECT customer_id
                FROM customers
                WHERE email = ?
            """, (email,)).fetchone()

            if existing:
                raise ValueError("Email already registered.")

            conn.execute("""
                INSERT INTO customers (
                    customer_id,
                    full_name,
                    email,
                    phone,
                    password_hash,
                    role
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                admin_id,
                "Pharmacy Administrator",
                email,
                "",
                hash_password(password),
                "ADMIN"
            ))

    print("\nAdmin account created successfully.")
    print("Admin ID:", admin_id)


if __name__ == "__main__":
    create_admin()