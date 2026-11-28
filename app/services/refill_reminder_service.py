from contextlib import closing

from app.database.db import get_connection


def get_reminder_preferences(customer_id):

    with closing(get_connection()) as conn:

        row = conn.execute("""
            SELECT
                reminders_enabled,
                reminder_days_before

            FROM refill_preferences

            WHERE customer_id = ?
        """, (customer_id,)).fetchone()

        if row is None:

            return {
                "reminders_enabled": False,
                "reminder_days_before": 3
            }

        return {
            "reminders_enabled": bool(
                row["reminders_enabled"]
            ),
            "reminder_days_before":
                row["reminder_days_before"]
        }


def update_reminder_preferences(
    customer_id,
    enabled,
    days_before=3
):

    if type(enabled) is not bool:
        raise ValueError("Invalid reminder preference.")

    if (
        type(days_before) is not int
        or not 0 <= days_before <= 30
    ):
        raise ValueError("Invalid reminder interval.")

    with closing(get_connection()) as conn:

        conn.execute("PRAGMA foreign_keys = ON")

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            customer = conn.execute("""
                SELECT customer_id
                FROM customers
                WHERE customer_id = ?
                  AND role = 'CUSTOMER'
            """, (customer_id,)).fetchone()

            if customer is None:
                raise ValueError("Invalid customer.")

            conn.execute("""
                INSERT INTO refill_preferences (
                    customer_id,
                    reminders_enabled,
                    reminder_days_before
                )

                VALUES (?, ?, ?)

                ON CONFLICT(customer_id)

                DO UPDATE SET

                    reminders_enabled =
                        excluded.reminders_enabled,

                    reminder_days_before =
                        excluded.reminder_days_before,

                    updated_at = CURRENT_TIMESTAMP

            """, (
                customer_id,
                int(enabled),
                days_before
            ))

            if not enabled:

                conn.execute("""
                    UPDATE refill_reminders

                    SET reminder_status = 'CANCELLED',
                        updated_at = CURRENT_TIMESTAMP

                    WHERE prediction_id IN (
                        SELECT prediction_id
                        FROM refill_predictions
                        WHERE customer_id = ?
                    )

                    AND reminder_status IN (
                        'PENDING',
                        'AVAILABLE'
                    )
                """, (customer_id,))

    return get_reminder_preferences(customer_id)


def schedule_customer_reminders(customer_id):

    with closing(get_connection()) as conn:

        conn.execute("PRAGMA foreign_keys = ON")

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            conn.execute("""
    UPDATE refill_reminders

    SET reminder_status = 'CANCELLED',
        updated_at = CURRENT_TIMESTAMP

    WHERE reminder_status IN (
        'PENDING',
        'AVAILABLE'
    )

    AND prediction_id IN (
        SELECT prediction_id
        FROM refill_predictions
        WHERE customer_id = ?
    )

    AND prediction_id NOT IN (
        SELECT rp.prediction_id

        FROM refill_predictions rp

        JOIN refill_preferences pref
            ON pref.customer_id = rp.customer_id

        JOIN medicines m
            ON m.product_id = rp.product_id

        WHERE rp.customer_id = ?
          AND pref.reminders_enabled = 1
          AND rp.prediction_status = 'ACTIVE'
          AND rp.data_source = 'VERIFIED_ORDERS'
          AND rp.confidence_level IN ('MEDIUM', 'HIGH')
          AND m.is_active = 1
          AND date(rp.predicted_refill_date)
              >= date('now', '-7 days')
    )
""", (customer_id, customer_id))

            cursor = conn.execute("""
                INSERT INTO refill_reminders (
                    prediction_id,
                    scheduled_date,
                    reminder_status
                )

                SELECT
                    rp.prediction_id,

                    date(
                        rp.predicted_refill_date,
                        '-' || pref.reminder_days_before
                        || ' days'
                    ),

                    'PENDING'

                FROM refill_predictions rp

                JOIN refill_preferences pref
                    ON pref.customer_id = rp.customer_id

                JOIN medicines m
                    ON m.product_id = rp.product_id

                WHERE rp.customer_id = ?
                  AND pref.reminders_enabled = 1
                  AND rp.prediction_status = 'ACTIVE'
                  AND rp.data_source = 'VERIFIED_ORDERS'
                  AND rp.confidence_level IN (
                      'MEDIUM',
                      'HIGH'
                  )
                  AND m.is_active = 1
                  AND date(rp.predicted_refill_date)
                      >= date('now', '-7 days')

                ON CONFLICT(prediction_id)

                DO UPDATE SET

                    scheduled_date =
                        excluded.scheduled_date,

                    reminder_status = 'PENDING',

                    updated_at = CURRENT_TIMESTAMP

                WHERE refill_reminders.reminder_status
    IN ('PENDING', 'CANCELLED')

OR (
    refill_reminders.reminder_status = 'AVAILABLE'

    AND refill_reminders.scheduled_date
        <> excluded.scheduled_date
)

            """, (customer_id,))

            return cursor.rowcount

def activate_due_reminders(customer_id=None):

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            cursor = conn.execute("""
                UPDATE refill_reminders

                SET reminder_status = 'AVAILABLE',
                    updated_at = CURRENT_TIMESTAMP

                WHERE reminder_status = 'PENDING'

                  AND scheduled_date <= date('now')

                  AND prediction_id IN (

                      SELECT rp.prediction_id

                      FROM refill_predictions rp

                      JOIN refill_preferences pref
                          ON pref.customer_id =
                             rp.customer_id

                      JOIN medicines m
                          ON m.product_id = rp.product_id

                      WHERE pref.reminders_enabled = 1

                        AND rp.prediction_status = 'ACTIVE'

                        AND rp.data_source = 'VERIFIED_ORDERS'

                        AND rp.confidence_level IN (
                            'MEDIUM',
                            'HIGH'
                        )

                        AND m.is_active = 1

                        AND date(rp.predicted_refill_date)
                            >= date('now', '-7 days')

                        AND refill_reminders.scheduled_date =
                            date(
                                rp.predicted_refill_date,
                                '-' ||
                                pref.reminder_days_before ||
                                ' days'
                            )

                        AND (
                            ? IS NULL
                            OR rp.customer_id = ?
                        )
                  )
            """, (customer_id, customer_id))

            return cursor.rowcount

def get_customer_reminders(customer_id):

    with closing(get_connection()) as conn:

        rows = conn.execute("""
            SELECT
                rr.reminder_id,
                rr.scheduled_date,
                rr.reminder_status,
                rp.product_id,
                rp.predicted_refill_date,
                rp.confidence_level,
                m.product_name

            FROM refill_reminders rr

            JOIN refill_predictions rp
                ON rp.prediction_id = rr.prediction_id

            JOIN medicines m
                ON m.product_id = rp.product_id

            JOIN refill_preferences pref
                ON pref.customer_id = rp.customer_id

            WHERE rp.customer_id = ?
              AND pref.reminders_enabled = 1
              AND rp.prediction_status = 'ACTIVE'
              AND rp.data_source = 'VERIFIED_ORDERS'
              AND rr.reminder_status = 'AVAILABLE'
              AND rr.scheduled_date <= date('now')
              AND rr.scheduled_date = date(
                    rp.predicted_refill_date,
                    '-' || pref.reminder_days_before || ' days'
               )
              AND rp.confidence_level IN ('MEDIUM', 'HIGH')
              AND m.is_active = 1
              AND date(rp.predicted_refill_date)
                  >= date('now', '-7 days')

            ORDER BY rr.scheduled_date
        """, (customer_id,)).fetchall()

        return [dict(row) for row in rows]


def dismiss_reminder(customer_id, reminder_id):

    if type(reminder_id) is not int or reminder_id <= 0:
        raise ValueError("Invalid reminder ID.")

    with closing(get_connection()) as conn:

        with conn:

            cursor = conn.execute("""
                UPDATE refill_reminders

                SET reminder_status = 'DISMISSED',
                    updated_at = CURRENT_TIMESTAMP

                WHERE reminder_id = ?
                  AND reminder_status = 'AVAILABLE'

                  AND prediction_id IN (
                      SELECT prediction_id
                      FROM refill_predictions
                      WHERE customer_id = ?
                  )
            """, (
                reminder_id,
                customer_id
            ))

            return cursor.rowcount == 1