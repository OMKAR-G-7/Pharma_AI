import os
import smtplib
import mimetypes

from pathlib import Path
from dotenv import load_dotenv
from email.message import EmailMessage
from jinja2 import Template


load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[2]
TEMPLATE_PATH = BASE_DIR / "app" / "templates" / "invoice_email.html"


def send_invoice_email(
    customer_email,
    invoice_number,
    pdf_path,
    customer_name="Customer",
    order_id="",
    transaction_id="",
    total_amount=0
):
    smtp_email = os.getenv("SMTP_EMAIL")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "465"))

    if not smtp_email or not smtp_password:
        raise ValueError("SMTP credentials are missing in .env")

    pdf_path = Path(pdf_path)

    if not pdf_path.is_absolute():
        pdf_path = BASE_DIR / pdf_path

    if not pdf_path.exists():
        raise FileNotFoundError(f"Invoice PDF not found: {pdf_path}")

    if not TEMPLATE_PATH.exists():
        raise FileNotFoundError("HTML email template not found")

    # Load HTML template
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as file:
        template = Template(file.read())

    html_content = template.render(
        customer_name=customer_name,
        invoice_number=invoice_number,
        order_id=order_id,
        transaction_id=transaction_id,
        total_amount=f"{float(total_amount):,.2f}"
    )

    # Create email
    message = EmailMessage()

    message["Subject"] = f"PharmAgent Invoice - {invoice_number}"
    message["From"] = smtp_email
    message["To"] = customer_email

    # Plain-text fallback
    message.set_content(
        f"""
Hello {customer_name},

Your payment has been successfully verified.

Order ID: {order_id}
Invoice Number: {invoice_number}
Transaction ID: {transaction_id}
Total Paid: INR {total_amount}

Please find your invoice attached.

Regards,
PharmAgent Team
"""
    )

    # HTML email body
    message.add_alternative(html_content, subtype="html")

    # Attach PDF invoice
    mime_type, _ = mimetypes.guess_type(str(pdf_path))
    mime_type = mime_type or "application/pdf"
    main_type, sub_type = mime_type.split("/", 1)

    with open(pdf_path, "rb") as pdf_file:
        message.add_attachment(
            pdf_file.read(),
            maintype=main_type,
            subtype=sub_type,
            filename=pdf_path.name
        )

    # Send email
    with smtplib.SMTP_SSL(smtp_server, smtp_port) as server:
        server.login(smtp_email, smtp_password)
        server.send_message(message)

    return {
        "status": "SENT",
        "recipient": customer_email,
        "invoice_number": invoice_number
    }

def send_registration_email(customer_email, customer_name, customer_id):

    subject = "Welcome to PharmAgent – Registration Successful"

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <body style="margin:0; padding:30px; background:#f1f5f9;
                 font-family:Arial,sans-serif;">

        <div style="max-width:600px; margin:auto; background:white;
                    border-radius:12px; overflow:hidden;">

            <div style="background:linear-gradient(135deg,#1769d2,#0ca6a6);
                        padding:30px; text-align:center; color:white;">

                <h1>PharmAgent</h1>
                <p>Your Smart Pharmacy Assistant</p>

            </div>

            <div style="padding:30px; color:#1e293b;">

                <h2 style="color:#16866b;">Welcome, {customer_name}!</h2>

                <p>Your PharmAgent account has been successfully created.</p>

                <div style="background:#f0fdfa; padding:20px;
                            border-radius:10px; margin:20px 0;">

                    <h3>Registration Details</h3>

                    <p><strong>Name:</strong> {customer_name}</p>
                    <p><strong>Customer ID:</strong> {customer_id}</p>
                    <p><strong>Email:</strong> {customer_email}</p>

                </div>

                <p>You can now log in and explore PharmAgent.</p>

                <p style="margin-top:30px;">
                    Regards,<br>
                    <strong>PharmAgent Team</strong>
                </p>

            </div>

            <div style="background:#f8fafc; padding:15px;
                        text-align:center; color:#64748b; font-size:12px;">

                Academic Project Demonstration · PharmAgent

            </div>

        </div>

    </body>
    </html>
    """

    from email.message import EmailMessage
    import os
    import smtplib

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = os.getenv("SMTP_EMAIL")
    message["To"] = customer_email

    message.set_content(
        f"Welcome {customer_name}! Your PharmAgent Customer ID is {customer_id}."
    )

    message.add_alternative(html_content, subtype="html")

    with smtplib.SMTP_SSL(
        os.getenv("SMTP_SERVER", "smtp.gmail.com"),
        int(os.getenv("SMTP_PORT", "465"))
    ) as server:

        server.login(
            os.getenv("SMTP_EMAIL"),
            os.getenv("SMTP_PASSWORD")
        )

        server.send_message(message)

    return True


from html import escape
import ssl


class NotificationDeliveryUncertain(Exception):
    pass


def send_notification_email(
    customer_email,
    customer_name,
    subject,
    body,
    message_id,
    attachment_path=None
):

    smtp_email = os.getenv("SMTP_EMAIL")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_server = os.getenv(
        "SMTP_SERVER",
        "smtp.gmail.com"
    )
    smtp_port = int(os.getenv("SMTP_PORT", "465"))

    if not smtp_email or not smtp_password:

        raise ValueError(
            "SMTP credentials are missing."
        )

    safe_name = escape(str(customer_name))
    safe_subject = escape(str(subject))
    safe_body = escape(str(body)).replace(
        "\n", "<br>"
    )

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <body style="margin:0;padding:30px;
                 background:#f1f5f9;
                 font-family:Arial,sans-serif;">

        <div style="max-width:600px;
                    margin:auto;
                    background:white;
                    border-radius:12px;
                    overflow:hidden;">

            <div style="background:#16866b;
                        color:white;
                        padding:25px;
                        text-align:center;">

                <h1>PharmAgent</h1>

                <p>Your Smart Pharmacy Assistant</p>

            </div>

            <div style="padding:30px;
                        color:#1e293b;">

                <h2>{safe_subject}</h2>

                <p>Hello {safe_name},</p>

                <div style="background:#f0fdfa;
                            padding:20px;
                            border-radius:8px;">

                    {safe_body}

                </div>

                <p>
                    Log in to PharmAgent to view
                    further details.
                </p>

                <p>
                    Regards,<br>
                    <strong>PharmAgent Team</strong>
                </p>

            </div>

            <div style="background:#f8fafc;
                        padding:15px;
                        text-align:center;
                        color:#64748b;
                        font-size:12px;">

                Academic Project Demonstration
                | TEST MODE

            </div>

        </div>

    </body>
    </html>
    """

    message = EmailMessage()

    message["Subject"] = f"PharmAgent - {subject}"

    message["From"] = smtp_email

    message["To"] = customer_email

    message["Message-ID"] = message_id

    message.set_content(
        f"""
Hello {customer_name},

{body}

Log in to PharmAgent to view further details.

Regards,
PharmAgent Team

Academic Project Demonstration | TEST MODE
"""
    )

    message.add_alternative(
        html_content,
        subtype="html"
    )

    if attachment_path:

        pdf_path = Path(attachment_path).resolve()

        invoice_dir = (
            BASE_DIR / "data" / "invoices"
        ).resolve()

        if (
            not pdf_path.is_relative_to(invoice_dir)
            or pdf_path.suffix.lower() != ".pdf"
            or not pdf_path.is_file()
        ):

            raise ValueError(
                "Invalid invoice attachment."
            )

        message.add_attachment(
            pdf_path.read_bytes(),
            maintype="application",
            subtype="pdf",
            filename=pdf_path.name
        )

    delivery_started = False

    try:

        with smtplib.SMTP_SSL(
            smtp_server,
            smtp_port,
            timeout=30,
            context=ssl.create_default_context()
        ) as server:

            server.login(
                smtp_email,
                smtp_password
            )

            delivery_started = True

            refused = server.send_message(message)

            if refused:

                raise RuntimeError(
                    "Email recipient refused."
                )

    except Exception as error:

        if delivery_started:

            raise NotificationDeliveryUncertain(
                "Email delivery requires verification."
            ) from error

        raise

    return {
        "status": "SENT",
        "message_id": message_id
    }