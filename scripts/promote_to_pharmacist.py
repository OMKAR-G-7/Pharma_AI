from app.database.db import get_connection


def promote_to_pharmacist():

    customer_id = input("Enter customer ID: ").strip()

    if not customer_id:
        print("Customer ID is required.")
        return

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT customer_id, full_name, email, role
            FROM customers
            WHERE customer_id = ?
        """, (customer_id,))

        customer = cursor.fetchone()

        if not customer:
            print("Customer not found.")
            return

        print("\nAccount details:")
        print("Name:", customer["full_name"])
        print("Email:", customer["email"])
        print("Current role:", customer["role"])

        if customer["role"] == "PHARMACIST":
            print("Account already has pharmacist privileges.")
            return

        confirmation = input(
            "\nType PROMOTE to grant pharmacist privileges: "
        ).strip()

        if confirmation != "PROMOTE":
            print("Operation cancelled.")
            return

        cursor.execute("""
            UPDATE customers
            SET role = 'PHARMACIST',
                updated_at = CURRENT_TIMESTAMP
            WHERE customer_id = ?
        """, (customer_id,))

        conn.commit()

        print("\nPharmacist account provisioned successfully.")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    promote_to_pharmacist()