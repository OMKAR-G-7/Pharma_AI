from uuid import uuid4
from contextlib import closing

from app.database.db import get_connection


def create_test_customer():

    unique_id = uuid4().hex
    customer_id = f"TEST_{unique_id}"

    with closing(get_connection()) as conn, conn:

        conn.execute("""
            INSERT INTO customers (
                customer_id,
                full_name,
                email,
                phone,
                address,
                role
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            customer_id,
            "Automated Test Customer",
            f"{unique_id}@example.com",
            "0000000000",
            "Automated Test Delivery Address",
            "CUSTOMER"
        ))

    return customer_id