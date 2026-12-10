from contextlib import closing

from app.database.db import get_connection


def queue_notification(
    conn,
    event_key,
    customer_id,
    event_type,
    order_id=None,
    submission_id=None
):

    cursor = conn.execute("""
        INSERT INTO notifications (
            event_key,
            customer_id,
            event_type,
            order_id,
            submission_id
        )

        VALUES (?, ?, ?, ?, ?)

        ON CONFLICT(event_key) DO NOTHING
    """, (
        event_key,
        customer_id,
        event_type,
        order_id,
        submission_id
    ))

    return cursor.rowcount == 1


def get_pending_notifications(limit=20):

    with closing(get_connection()) as conn:

        rows = conn.execute("""
            SELECT notification_id

            FROM notifications

            WHERE notification_status = 'PENDING'

              AND next_attempt_at <= CURRENT_TIMESTAMP

            ORDER BY notification_id

            LIMIT ?
        """, (limit,)).fetchall()

        return [
            row["notification_id"]
            for row in rows
        ]


def claim_notification(notification_id):

    with closing(get_connection()) as conn:

        with conn:

            cursor = conn.execute("""
                UPDATE notifications

                SET notification_status = 'PROCESSING',

                    attempts = attempts + 1,

                    updated_at = CURRENT_TIMESTAMP

                WHERE notification_id = ?

                  AND notification_status = 'PENDING'

                  AND next_attempt_at <= CURRENT_TIMESTAMP

            """, (notification_id,))

            if cursor.rowcount != 1:

                return None

            row = conn.execute("""
                SELECT
                    n.*,
                    c.email,
                    c.full_name

                FROM notifications n

                JOIN customers c
                    ON c.customer_id = n.customer_id

                WHERE n.notification_id = ?
            """, (notification_id,)).fetchone()

            if row is None:

                raise ValueError(
                    "Notification customer not found."
                )

            return dict(row)


def mark_notification_sent(notification_id):

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("""
                UPDATE notifications

                SET notification_status = 'SENT',

                    sent_at = CURRENT_TIMESTAMP,

                    updated_at = CURRENT_TIMESTAMP,

                    last_error = NULL

                WHERE notification_id = ?

                  AND notification_status = 'PROCESSING'

            """, (notification_id,))


def mark_notification_failed(
    notification_id,
    error,
    max_attempts=3,
    uncertain_delivery=False
):

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("""
                UPDATE notifications

                SET notification_status = CASE

                    WHEN ? = 1
                    THEN 'REVIEW_REQUIRED'

                    WHEN attempts >= ?
                    THEN 'FAILED'

                    ELSE 'PENDING'

                END,

                last_error = ?,

                next_attempt_at = datetime(
                    'now',
                    '+60 seconds'
                ),

                updated_at = CURRENT_TIMESTAMP

                WHERE notification_id = ?

                  AND notification_status = 'PROCESSING'

            """, (
                int(uncertain_delivery),
                max_attempts,
                type(error).__name__,
                notification_id
            ))


def recover_interrupted_notifications():

    with closing(get_connection()) as conn:

        with conn:

            cursor = conn.execute("""
                UPDATE notifications

                SET notification_status = 'REVIEW_REQUIRED',

                    last_error = 'InterruptedDelivery',

                    updated_at = CURRENT_TIMESTAMP

                WHERE notification_status = 'PROCESSING'

                  AND updated_at <= datetime(
                      'now',
                      '-10 minutes'
                  )
            """)

            return cursor.rowcount


def get_notification_summary():

    with closing(get_connection()) as conn:

        rows = conn.execute("""
            SELECT
                notification_status,
                COUNT(*) AS total

            FROM notifications

            GROUP BY notification_status
        """).fetchall()

        summary = {
            "PENDING": 0,
            "PROCESSING": 0,
            "SENT": 0,
            "FAILED": 0,
            "REVIEW_REQUIRED": 0
        }

        for row in rows:

            summary[row["notification_status"]] = row["total"]

        return summary