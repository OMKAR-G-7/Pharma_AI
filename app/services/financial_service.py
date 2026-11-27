from contextlib import closing
from datetime import date

from app.database.db import get_connection


EXPENSE_CATEGORIES = {
    "RENT",
    "SALARY",
    "ELECTRICITY",
    "DELIVERY",
    "PACKAGING",
    "MAINTENANCE",
    "SOFTWARE",
    "MARKETING",
    "OTHER"
}


def calculate_financials(conn):

    def scalar(query, params=()):

        return conn.execute(
            query, params
        ).fetchone()[0]

    # Payment collections.

    gross_payments = scalar("""
        SELECT COALESCE(SUM(pt.amount), 0)
        FROM payment_transactions pt
        JOIN orders o
            ON o.order_id = pt.order_id
        WHERE pt.payment_status IN (
            'SUCCESS',
            'REFUNDED'
        )
          AND pt.currency = 'INR'
    """)

    processed_refunds = scalar("""
        SELECT COALESCE(SUM(amount), 0)
        FROM refunds
        WHERE refund_status = 'PROCESSED'
          AND currency = 'INR'
    """)

    pending_refunds = scalar("""
        SELECT COALESCE(SUM(amount), 0)
        FROM refunds
        WHERE refund_status != 'PROCESSED'
          AND currency = 'INR'
    """)

    net_collections = (
        gross_payments - processed_refunds
    )

    # Recognize revenue for delivered/completed orders.

    recognized_revenue = scalar("""
        SELECT COALESCE(SUM(pt.amount), 0)
        FROM payment_transactions pt

        JOIN orders o
            ON o.order_id = pt.order_id

        WHERE o.order_status IN (
            'DELIVERED',
            'COMPLETED'
        )

          AND pt.payment_status = 'SUCCESS'
          AND pt.currency = 'INR'

          AND NOT EXISTS (
              SELECT 1
              FROM refunds r
              WHERE r.order_id = o.order_id
          )
    """)

    # Historical cost of goods sold.

    costs = conn.execute("""
        SELECT

            COUNT(*) AS total_items,

            COALESCE(SUM(
                CASE
                    WHEN oc.unit_cost_paise IS NULL
                      OR oc.quantity != oi.quantity
                    THEN 1
                    ELSE 0
                END
            ), 0) AS missing_cost_items,

            COALESCE(SUM(
                CASE
                    WHEN oc.quantity = oi.quantity
                    THEN oc.unit_cost_paise * oc.quantity
                    ELSE 0
                END
            ), 0) AS known_cogs

        FROM order_items oi

        JOIN orders o
            ON o.order_id = oi.order_id

        LEFT JOIN order_item_costs oc
            ON oc.order_item_id = oi.order_item_id

        WHERE o.order_status IN (
            'DELIVERED',
            'COMPLETED'
        )

          AND EXISTS (
              SELECT 1
              FROM payment_transactions pt
              WHERE pt.order_id = o.order_id
                AND pt.payment_status = 'SUCCESS'
                AND pt.currency = 'INR'
          )

          AND NOT EXISTS (
              SELECT 1
              FROM refunds r
              WHERE r.order_id = o.order_id
          )
    """).fetchone()

    known_cogs = costs["known_cogs"]

    missing_cost_items = costs["missing_cost_items"]

    # Operating expenses.

    expense_count = scalar("""
        SELECT COUNT(*)
        FROM operating_expenses
        WHERE expense_status = 'ACTIVE'
    """)

    operating_expenses = scalar("""
        SELECT COALESCE(SUM(amount_paise), 0)
        FROM operating_expenses
        WHERE expense_status = 'ACTIVE'
    """)

    gross_profit = None

    net_profit = None

    profit_margin = None

    if missing_cost_items:

        profit_status = "COST_DATA_REQUIRED"

    elif recognized_revenue == 0:

        profit_status = "NO_RECOGNIZED_REVENUE"

    elif not costs["total_items"]:

        profit_status = "ORDER_DATA_REQUIRED"

    else:

        gross_profit = (
            recognized_revenue - known_cogs
        )

        net_profit = (
            gross_profit - operating_expenses
        )

        profit_margin = round(
            net_profit / recognized_revenue * 100,
            2
        )

        profit_status = "ESTIMATED"

    # Inventory valuation.

    valuation = conn.execute("""
        SELECT

            COALESCE(SUM(
                i.stock_quantity * pc.unit_cost_paise
            ), 0) AS known_value,

            COALESCE(SUM(
                CASE
                    WHEN pc.unit_cost_paise IS NULL
                    THEN 1
                    ELSE 0
                END
            ), 0) AS missing_cost_products

        FROM inventory i

        JOIN medicines m
            ON m.product_id = i.product_id

        LEFT JOIN medicine_purchase_costs pc
            ON pc.product_id = i.product_id

        WHERE m.is_active = 1
          AND i.stock_quantity > 0
          AND i.inventory_source IN (
              'REAL',
              'SIMULATED'
          )
    """).fetchone()

    return {
        "currency": "INR",

        "payment_mode": "TEST",

        "gross_payments": gross_payments / 100,

        "processed_refunds": processed_refunds / 100,

        "pending_refunds": pending_refunds / 100,

        "net_collections": net_collections / 100,

        "recognized_revenue": recognized_revenue / 100,

        "known_cogs": known_cogs / 100,

        "cost_of_goods_sold": (
            known_cogs / 100
            if not missing_cost_items
            else None
        ),

        "missing_cost_items": missing_cost_items,

        "gross_profit": (
            gross_profit / 100
            if gross_profit is not None
            else None
        ),

        "operating_expenses": operating_expenses / 100,

        "expense_count": expense_count,

        "profit": (
            net_profit / 100
            if net_profit is not None
            else None
        ),

        "profit_margin_percent": profit_margin,

        "profit_status": profit_status,

        "known_inventory_value": (
            valuation["known_value"] / 100
        ),

        "inventory_products_missing_cost": (
            valuation["missing_cost_products"]
        )
    }


def get_financial_summary():

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        return calculate_financials(conn)


def require_financial_admin(conn, admin_id):

    admin = conn.execute("""
        SELECT customer_id
        FROM customers
        WHERE customer_id = ?
          AND role = 'ADMIN'
    """, (admin_id,)).fetchone()

    if not admin:

        raise PermissionError(
            "Administrator authorization required."
        )


def add_expense(
    admin_id,
    category,
    description,
    amount_paise,
    expense_date
):

    category = category.strip().upper()

    description = description.strip()

    if category not in EXPENSE_CATEGORIES:

        raise ValueError("Invalid expense category.")

    if not 5 <= len(description) <= 500:

        raise ValueError(
            "Description must contain 5–500 characters."
        )

    if type(amount_paise) is not int or amount_paise <= 0:

        raise ValueError("Invalid expense amount.")

    parsed_date = date.fromisoformat(expense_date)

    if parsed_date > date.today():

        raise ValueError(
            "Expense date cannot be in the future."
        )

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_financial_admin(conn, admin_id)

            cursor = conn.execute("""
                INSERT INTO operating_expenses (
                    category,
                    description,
                    amount_paise,
                    expense_date,
                    recorded_by
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                category,
                description,
                amount_paise,
                parsed_date.isoformat(),
                admin_id
            ))

            return {
                "expense_id": cursor.lastrowid,
                "decision": "SUCCESS",
                "amount": amount_paise / 100
            }


def get_expenses(limit=50, offset=0):

    limit = max(1, min(limit, 100))

    offset = max(0, offset)

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        total = conn.execute("""
            SELECT COUNT(*)
            FROM operating_expenses
        """).fetchone()[0]

        rows = conn.execute("""
            SELECT
                e.*,
                c.full_name AS recorded_by_name

            FROM operating_expenses e

            LEFT JOIN customers c
                ON c.customer_id = e.recorded_by

            ORDER BY e.expense_date DESC,
                     e.expense_id DESC

            LIMIT ? OFFSET ?
        """, (limit, offset)).fetchall()

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": [dict(row) for row in rows]
        }


def void_expense(expense_id, admin_id, reason):

    reason = reason.strip()

    if not 5 <= len(reason) <= 500:

        raise ValueError(
            "Reason must contain 5–500 characters."
        )

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_financial_admin(conn, admin_id)

            cursor = conn.execute("""
                UPDATE operating_expenses

                SET expense_status = 'VOIDED',
                    voided_by = ?,
                    void_reason = ?,
                    voided_at = CURRENT_TIMESTAMP

                WHERE expense_id = ?
                  AND expense_status = 'ACTIVE'
            """, (
                admin_id,
                reason,
                expense_id
            ))

            if cursor.rowcount != 1:

                raise ValueError(
                    "Expense not found or already voided."
                )

            return {
                "expense_id": expense_id,
                "expense_status": "VOIDED",
                "decision": "SUCCESS"
            }