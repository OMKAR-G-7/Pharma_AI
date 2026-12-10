import os

from dotenv import load_dotenv

from app.services.notification_service import (
    get_pending_notifications,
    claim_notification,
    mark_notification_sent,
    mark_notification_failed,
    recover_interrupted_notifications
)

from app.services.email_service import (
    send_notification_email,
    NotificationDeliveryUncertain
)

from pathlib import Path
from contextlib import closing

from app.database.db import get_connection

from app.services.invoice_service import (
    INVOICE_DIR,
    INVOICE_ELIGIBLE_STATUSES
)


load_dotenv()


NOTIFICATION_MESSAGES = {

    "PRESCRIPTION_UPLOADED": (
        "Prescription Received",
        "Your prescription has been received "
        "and is awaiting pharmacist review."
    ),

    "PRESCRIPTION_APPROVED": (
        "Prescription Approved",
        "Your prescription has been approved "
        "by our pharmacist."
    ),

    "PRESCRIPTION_REJECTED": (
        "Prescription Rejected",
        "Your prescription could not be approved. "
        "Please check your account for further details "
        "and any applicable refund updates."
    ),

    "PAYMENT_SUCCESS": (
        "Payment Successful",
        "Your test payment has been successfully verified."
    ),

    "ORDER_CONFIRMED": (
        "Order Confirmed",
        "Your order has passed validation "
        "and is being prepared."
    ),

    "ORDER_PACKED": (
        "Order Packed",
        "Your order has been packed in our demo workflow."
    ),

    "ORDER_DISPATCHED": (
        "Order Dispatched",
        "Your order has reached the simulated "
        "dispatch stage."
    ),

    "ORDER_DELIVERED": (
        "Order Delivered",
        "Your order has reached the simulated "
        "delivery stage."
    ),

    "ORDER_COMPLETED": (
        "Order Completed",
        "Your demonstration order has been completed."
    ),

    "REFUND_INITIATED": (
        "Refund Initiated",
        "Your test payment refund has been initiated."
    ),

    "REFUND_COMPLETED": (
        "Refund Completed",
        "Your test payment refund has been processed."
    ),

    "INVOICE_GENERATED": (
        "Invoice Available",
        "Your demonstration invoice is ready. "
        "You can download it from My Orders."
    )
}


class NotificationAgent:

    def is_enabled(self):

        return (
            os.getenv(
                "NOTIFICATION_ENABLED",
                "false"
            ).lower() == "true"

            and os.getenv(
                "NOTIFICATION_MODE",
                "TEST"
            ).upper() == "TEST"

            and bool(
                os.getenv(
                    "NOTIFICATION_TEST_EMAIL",
                    ""
                ).strip()
            )
        )

    def get_max_attempts(self):

        return max(
            1,
            min(
                int(
                    os.getenv(
                        "NOTIFICATION_MAX_ATTEMPTS",
                        "3"
                    )
                ),
                5
            )
        )

    def build_message(self, notification):

        event_type = notification["event_type"]

        if event_type not in NOTIFICATION_MESSAGES:

            raise ValueError(
                "Unsupported notification event."
            )

        subject, body = NOTIFICATION_MESSAGES[event_type]

        return {
            "subject": f"[TEST] {subject}",
            "body": body
        }

    def get_invoice_attachment(self, notification):

        if notification["event_type"] != "INVOICE_GENERATED":

            return None

        order_id = notification["order_id"]
        customer_id = notification["customer_id"]

        with closing(get_connection()) as conn:

            invoice = conn.execute("""
                SELECT
                    i.invoice_number,
                    i.pdf_path,
                    o.order_status,
                    c.email

                FROM invoices i

                JOIN orders o
                    ON o.order_id = i.order_id

                JOIN customers c
                    ON c.customer_id = o.customer_id

                WHERE i.order_id = ?

                  AND i.customer_id = ?

                  AND o.customer_id = i.customer_id

                  AND c.role = 'CUSTOMER'

                  AND EXISTS (
                      SELECT 1
                      FROM payment_transactions pt
                      WHERE pt.order_id = o.order_id
                        AND pt.payment_status = 'SUCCESS'
                  )

                  AND NOT EXISTS (
                      SELECT 1
                      FROM refunds r
                      WHERE r.order_id = o.order_id
                  )

            """, (
                order_id,
                customer_id
            )).fetchone()

        if invoice is None:

            raise ValueError(
                "Eligible invoice not found."
            )

        if invoice["order_status"] not in INVOICE_ELIGIBLE_STATUSES:

            raise ValueError(
                "Invoice is not eligible for delivery."
            )

        test_email = os.getenv(
            "NOTIFICATION_TEST_EMAIL",
            ""
        ).strip().lower()

        if invoice["email"].strip().lower() != test_email:

            raise ValueError(
                "Invoice does not belong to the test account."
            )

        pdf_path = Path(
            invoice["pdf_path"]
        ).resolve()

        expected_path = (
            INVOICE_DIR / f"PA-{order_id:06d}.pdf"
        ).resolve()

        if (
            pdf_path != expected_path
            or not pdf_path.is_relative_to(
                INVOICE_DIR.resolve()
            )
            or not pdf_path.is_file()
            or pdf_path.stat().st_size == 0
        ):

            raise ValueError(
                "Invalid invoice PDF."
            )

        return str(pdf_path)


    def process_notification(self, notification_id):

        if not self.is_enabled():

            return {
                "decision": "DISABLED"
            }

        notification = claim_notification(
            notification_id
        )

        if not notification:

            return {
                "decision": "SKIPPED"
            }

        test_email = os.getenv(
            "NOTIFICATION_TEST_EMAIL",
            ""
        ).strip().lower()

        customer_email = str(
            notification.get("email") or ""
        ).strip().lower()

        if not test_email or customer_email != test_email:

            mark_notification_failed(
                notification_id,
                ValueError("Test account mismatch."),
                max_attempts=1
            )

            return {
                "decision": "TEST_ACCOUNT_MISMATCH"
            }

        delivery_started = False

        try:

            message = self.build_message(
                notification
            )

            recipient = os.getenv(
                "NOTIFICATION_TEST_EMAIL",
                ""
            ).strip()

            message_id = (
                f"<pharmagent-notification-"
                f"{notification_id}@pharmagent.invalid>"
            )

            attachment_path = self.get_invoice_attachment(
                notification
            )

            send_notification_email(
                customer_email=recipient,
                customer_name="Demo Customer",
                subject=message["subject"],
                body=message["body"],
                message_id=message_id,
                attachment_path=attachment_path
            )

            delivery_started = True

            mark_notification_sent(
                notification_id
            )

            return {
                "notification_id": notification_id,
                "event_type": notification["event_type"],
                "decision": "SENT"
            }

        except NotificationDeliveryUncertain as error:

            mark_notification_failed(
                notification_id,
                error,
                max_attempts=self.get_max_attempts(),
                uncertain_delivery=True
            )

            return {
                "notification_id": notification_id,
                "decision": "REVIEW_REQUIRED"
            }

        except Exception as error:

            mark_notification_failed(
                notification_id,
                error,
                max_attempts=self.get_max_attempts(),
                uncertain_delivery=delivery_started
            )

            return {
                "notification_id": notification_id,
                "decision": "FAILED_ATTEMPT",
                "error_type": type(error).__name__
            }

    def process_pending_notifications(self):

        if not self.is_enabled():

            return []

        recover_interrupted_notifications()

        results = []

        for notification_id in get_pending_notifications():

            result = self.process_notification(
                notification_id
            )

            results.append(result)

        return results