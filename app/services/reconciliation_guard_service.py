def ensure_no_reconciliation_hold(
    conn,
    order_id,
    cart_id
):

    hold = conn.execute("""
        SELECT 1

        FROM payment_reconciliation_holds

        WHERE order_id = ?
           OR cart_id = ?

        LIMIT 1
    """, (
        order_id,
        cart_id
    )).fetchone()

    if hold is not None:

        raise ValueError(
            "Payment reconciliation is required "
            "before this order can proceed."
        )