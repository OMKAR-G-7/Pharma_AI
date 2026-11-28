"""Customer-owned delivery choices; cart selection is separate from profile."""
from contextlib import closing
from app.database.db import get_connection


def addresses(customer_id):
    with closing(get_connection()) as conn:
        rows = conn.execute("SELECT address_id, label, address, is_default FROM saved_delivery_addresses WHERE customer_id=? ORDER BY is_default DESC, address_id DESC", (customer_id,)).fetchall()
        profile = conn.execute("SELECT address FROM customers WHERE customer_id=?", (customer_id,)).fetchone()
        result = [dict(row) for row in rows]
        if profile and profile[0] and profile[0].strip():
            result.insert(0 if not any(r["is_default"] for r in result) else len(result), {"address_id": 0, "label": "Profile address", "address": profile[0].strip(), "is_default": not any(r["is_default"] for r in result)})
        return result


def selected_address(conn, cart_id, customer_id):
    exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cart_delivery_addresses'").fetchone()
    row = conn.execute("SELECT address FROM cart_delivery_addresses WHERE cart_id=? AND customer_id=?", (cart_id, customer_id)).fetchone() if exists else None
    if row:
        return row[0]
    if exists and "is_default" in {r[1] for r in conn.execute("PRAGMA table_info(saved_delivery_addresses)")}:
        row = conn.execute("SELECT address FROM saved_delivery_addresses WHERE customer_id=? AND is_default=1", (customer_id,)).fetchone()
        if row:
            return row[0]
    row = conn.execute("SELECT address FROM customers WHERE customer_id=?", (customer_id,)).fetchone()
    return row[0].strip() if row and row[0] else None


def select_address(cart_id, customer_id, address_id, address, label, save):
    with closing(get_connection()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        if not conn.execute("SELECT 1 FROM carts WHERE cart_id=? AND customer_id=? AND status='ACTIVE'", (cart_id, customer_id)).fetchone():
            raise ValueError("Active cart not found.")
        if conn.execute("SELECT 1 FROM orders WHERE cart_id=? AND order_status <> 'PAYMENT_INIT_FAILED'", (cart_id,)).fetchone():
            raise ValueError("An order already exists. Its delivery address cannot be changed.")
        if address_id is not None:
            if address_id == 0:
                row = conn.execute("SELECT address FROM customers WHERE customer_id=?", (customer_id,)).fetchone()
            else:
                row = conn.execute("SELECT address FROM saved_delivery_addresses WHERE address_id=? AND customer_id=?", (address_id, customer_id)).fetchone()
            address = row[0] if row else None
        address = (address or '').strip()
        if not 10 <= len(address) <= 500:
            raise ValueError("Enter a complete delivery address (10–500 characters).")
        if save and address_id is None:
            conn.execute("INSERT OR IGNORE INTO saved_delivery_addresses(customer_id,label,address) VALUES (?,?,?)", (customer_id,label,address))
        conn.execute("INSERT INTO cart_delivery_addresses(cart_id,customer_id,address) VALUES (?,?,?) ON CONFLICT(cart_id) DO UPDATE SET address=excluded.address", (cart_id,customer_id,address))
        return address


def manage_address(customer_id, action, address_id=None, address=None, label="Home"):
    import sqlite3
    with closing(get_connection()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        if not conn.execute("SELECT 1 FROM customers WHERE customer_id=? AND role='CUSTOMER'", (customer_id,)).fetchone():
            raise ValueError("Customer not found.")
        if action in ("edit", "delete", "default") and address_id != 0:
            if not conn.execute("SELECT 1 FROM saved_delivery_addresses WHERE customer_id=? AND address_id=?", (customer_id,address_id)).fetchone():
                raise ValueError("Saved address not found.")
        if action in ("add", "edit"):
            address = (address or "").strip()
            if not 10 <= len(address) <= 500 or label not in ("Home","Work","Other"):
                raise ValueError("Enter a complete address and valid label.")
            try:
                if action == "add":
                    conn.execute("INSERT INTO saved_delivery_addresses(customer_id,label,address) VALUES (?,?,?)", (customer_id,label,address))
                elif address_id != 0:
                    conn.execute("UPDATE saved_delivery_addresses SET label=?,address=? WHERE customer_id=? AND address_id=?", (label,address,customer_id,address_id))
                else:
                    raise ValueError("Edit the profile address in Personal details.")
            except sqlite3.IntegrityError as error:
                raise ValueError("This address is already saved.") from error
        elif action == "delete" and address_id != 0:
            conn.execute("DELETE FROM saved_delivery_addresses WHERE customer_id=? AND address_id=?", (customer_id,address_id))
        elif action == "default":
            if address_id == 0 and not conn.execute("SELECT 1 FROM customers WHERE customer_id=? AND length(trim(address))>=10", (customer_id,)).fetchone():
                raise ValueError("Add a profile address first.")
            conn.execute("UPDATE saved_delivery_addresses SET is_default=CASE WHEN address_id=? THEN 1 ELSE 0 END WHERE customer_id=?", (address_id,customer_id))
        else:
            raise ValueError("Invalid address action.")
