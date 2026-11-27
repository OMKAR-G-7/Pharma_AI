from contextlib import closing
from pathlib import Path

from app.database.db import get_connection


PRESCRIPTION_STORAGE = Path("data/prescriptions").resolve()


def get_pharmacist_statistics():

    with closing(get_connection()) as conn:

        rows = conn.execute("""
            SELECT verification_status, COUNT(*) AS total
            FROM prescription_submissions
            GROUP BY verification_status
        """).fetchall()

        counts = {
            row["verification_status"]: row["total"]
            for row in rows
        }

        return {
            "total": sum(counts.values()),
            "pending": (
                counts.get("SUBMITTED", 0)
                + counts.get("UNDER_REVIEW", 0)
            ),
            "approved": counts.get("APPROVED", 0),
            "rejected": counts.get("REJECTED", 0)
        }


def get_pharmacist_prescriptions(status="PENDING"):

    allowed_statuses = {
        "PENDING",
        "SUBMITTED",
        "UNDER_REVIEW",
        "APPROVED",
        "REJECTED",
        "ALL"
    }

    if status not in allowed_statuses:
        raise ValueError("Invalid prescription status.")

    query = """
        SELECT
            ps.submission_id,
            ps.customer_id,
            c.full_name AS customer_name,
            ps.product_id,
            m.product_name,
            ps.cart_id,
            ps.verification_status,
            ps.submitted_at,
            ps.reviewed_at,
            ps.reviewed_by,
            ps.review_notes,
            ps.valid_until,
            ps.authorized_quantity,
            ps.used_quantity

        FROM prescription_submissions ps

        LEFT JOIN customers c
            ON c.customer_id = ps.customer_id

        LEFT JOIN medicines m
            ON m.product_id = ps.product_id
    """

    params = []

    if status == "PENDING":

        query += """
            WHERE ps.verification_status
            IN ('SUBMITTED', 'UNDER_REVIEW')
        """

    elif status != "ALL":

        query += """
            WHERE ps.verification_status = ?
        """

        params.append(status)

    query += """
        ORDER BY
            CASE
                WHEN ps.verification_status IN (
                    'SUBMITTED', 'UNDER_REVIEW'
                ) THEN 0
                ELSE 1
            END,
            ps.submitted_at DESC,
            ps.submission_id DESC
    """

    with closing(get_connection()) as conn:

        rows = conn.execute(query, params).fetchall()

        return [dict(row) for row in rows]


def get_prescription_document(submission_id: int):

    with closing(get_connection()) as conn:

        row = conn.execute("""
            SELECT file_path
            FROM prescription_submissions
            WHERE submission_id = ?
        """, (submission_id,)).fetchone()

    if not row or not row["file_path"]:
        raise FileNotFoundError("Prescription not found.")

    file_path = Path(row["file_path"]).resolve()

    if not file_path.is_relative_to(PRESCRIPTION_STORAGE):
        raise PermissionError("Invalid prescription path.")

    if not file_path.is_file():
        raise FileNotFoundError("Prescription document not found.")

    allowed_types = {
        ".pdf": "application/pdf",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png"
    }

    media_type = allowed_types.get(
        file_path.suffix.lower()
    )

    if not media_type:
        raise ValueError("Unsupported prescription format.")

    return file_path, media_type