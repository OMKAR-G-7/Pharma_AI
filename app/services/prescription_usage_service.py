from datetime import date


def allocate_prescription_usage(
    conn,
    submission_id: int,
    order_item_id: int,
    requested_quantity: int
):
    """
    Allocate prescription quantity inside an existing
    SQLite write transaction.

    The caller MUST start BEGIN IMMEDIATE before calling.
    The caller is responsible for commit or rollback.
    """

    if submission_id <= 0 or order_item_id <= 0:
        raise ValueError("Invalid prescription or order item.")

    if (
        isinstance(requested_quantity, bool)
        or not isinstance(requested_quantity, int)
        or requested_quantity <= 0
    ):
        raise ValueError("Requested quantity must be positive.")

    # Prevent duplicate allocation.
    existing = conn.execute("""
        SELECT usage_id
        FROM prescription_usage
        WHERE order_item_id = ?
    """, (order_item_id,)).fetchone()

    if existing:
        raise ValueError(
            "Prescription already allocated to this order item."
        )

    # Verify that the order item matches the prescription.
    record = conn.execute("""
        SELECT
            ps.submission_id,
            ps.customer_id,
            ps.product_id,
            ps.cart_id,
            ps.verification_status,
            ps.reviewed_by,
            ps.reviewed_at,
            ps.valid_until,
            ps.authorized_quantity,
            ps.used_quantity,
            oi.quantity AS order_quantity,
            oi.product_id AS order_product_id,
            o.customer_id AS order_customer_id,
            o.cart_id AS order_cart_id
        FROM prescription_submissions ps
        CROSS JOIN order_items oi
        JOIN orders o
            ON o.order_id = oi.order_id
        WHERE ps.submission_id = ?
          AND oi.order_item_id = ?
    """, (submission_id, order_item_id)).fetchone()

    if record is None:
        raise ValueError("Prescription or order item not found.")

    if record["verification_status"] != "APPROVED":
        raise ValueError("Prescription is not approved.")

    if not record["reviewed_by"] or not record["reviewed_at"]:
        raise ValueError("Prescription review is incomplete.")

    if record["customer_id"] != record["order_customer_id"]:
        raise ValueError("Prescription customer mismatch.")

    if record["product_id"] != record["order_product_id"]:
        raise ValueError("Prescription medicine mismatch.")

    if record["cart_id"] is not None:
        if record["cart_id"] != record["order_cart_id"]:
            raise ValueError("Prescription cart mismatch.")

    if record["order_quantity"] != requested_quantity:
        raise ValueError("Order quantity mismatch.")

    if (
        record["valid_until"] is None
        or record["authorized_quantity"] is None
    ):
        raise ValueError("Prescription authorization is incomplete.")

    try:
        expiry = date.fromisoformat(str(record["valid_until"]))
    except ValueError:
        raise ValueError("Invalid prescription expiry date.")

    if expiry < date.today():
        raise ValueError("Prescription has expired.")

    remaining = (
        record["authorized_quantity"] - record["used_quantity"]
    )

    if remaining < requested_quantity:
        raise ValueError("Insufficient prescription quantity.")

    # Conditional update prevents exceeding authorization.
    cursor = conn.execute("""
        UPDATE prescription_submissions
        SET used_quantity = used_quantity + ?
        WHERE submission_id = ?
          AND verification_status = 'APPROVED'
          AND used_quantity + ? <= authorized_quantity
    """, (
        requested_quantity,
        submission_id,
        requested_quantity
    ))

    if cursor.rowcount != 1:
        raise ValueError("Prescription allocation failed.")

    conn.execute("""
        INSERT INTO prescription_usage (
            submission_id,
            order_item_id,
            quantity
        )
        VALUES (?, ?, ?)
    """, (
        submission_id,
        order_item_id,
        requested_quantity
    ))

    return {
        "submission_id": submission_id,
        "order_item_id": order_item_id,
        "allocated_quantity": requested_quantity,
        "remaining_quantity": remaining - requested_quantity
    }