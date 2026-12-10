from datetime import date, timedelta


def get_inventory_demand(conn, lookback_days=90):

    if type(lookback_days) is not int:
        raise ValueError("Invalid lookback period.")

    if not 1 <= lookback_days <= 365:
        raise ValueError("Invalid lookback period.")

    today = date.today()

    start_date = today - timedelta(days=lookback_days)

    rows = conn.execute("""
        SELECT
            oi.product_id,
            date(o.created_at) AS demand_date,
            SUM(oi.quantity) AS quantity

        FROM order_items oi

        JOIN orders o
            ON o.order_id = oi.order_id

        JOIN medicines m
            ON m.product_id = oi.product_id

        WHERE o.order_status IN ('COMPLETED', 'DELIVERED')

          AND m.is_active = 1

          AND oi.quantity > 0

          AND date(o.created_at) >= ?

          AND date(o.created_at) < ?

          AND (
              SELECT COUNT(*)
              FROM payment_transactions pt
              WHERE pt.order_id = o.order_id
          ) = 1

          AND EXISTS (
              SELECT 1
              FROM payment_transactions pt
              WHERE pt.order_id = o.order_id
                AND pt.payment_status = 'SUCCESS'
                AND pt.currency = 'INR'
                AND pt.amount > 0
                AND pt.amount = ROUND(o.total_amount * 100)
                AND TRIM(COALESCE(
                    pt.razorpay_payment_id, ''
                )) != ''
          )

          AND NOT EXISTS (
              SELECT 1
              FROM refunds r
              WHERE r.order_id = o.order_id
          )

          AND NOT EXISTS (
              SELECT 1
              FROM payment_reconciliation_holds h
              WHERE h.order_id = o.order_id
                 OR h.cart_id = o.cart_id
          )

        GROUP BY
            oi.product_id,
            date(o.created_at)

        ORDER BY demand_date

    """, (
        start_date.isoformat(),
        today.isoformat()
    )).fetchall()

    grouped = {}

    for row in rows:

        grouped.setdefault(
            row["product_id"], {}
        )[row["demand_date"]] = row["quantity"]

    result = {}

    for product_id, observations in grouped.items():

        first_date = date.fromisoformat(
            min(observations)
        )

        observation_days = (today - first_date).days

        daily_demand = []

        for offset in range(observation_days):

            day = first_date + timedelta(days=offset)

            daily_demand.append(
                observations.get(day.isoformat(), 0)
            )

        result[product_id] = daily_demand

    return result