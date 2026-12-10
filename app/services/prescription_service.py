import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH = BASE_DIR / "data" / "pharmagent.db"


def get_prescription_policy(product_id: int):

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                product_id,
                prescription_required,
                verification_source,
                last_verified
            FROM prescription_policies
            WHERE product_id = ?
        """, (product_id,))

        result = cursor.fetchone()

        if result is None:
            return {
                "product_id": product_id,
                "prescription_required": "UNKNOWN",
                "message": "Prescription policy has not been verified."
            }

        policy = dict(result)

        messages = {
            "TRUE": "Prescription verification is required.",
            "FALSE": "Prescription is not required according to the recorded policy.",
            "UNKNOWN": "Prescription policy has not been verified."
        }

        policy_status = policy.get("prescription_required")

        if policy_status not in messages:
            policy["prescription_required"] = "UNKNOWN"
            policy["message"] = "Prescription policy contains an invalid value and requires verification."
        else:
            policy["message"] = messages[policy_status]

        return policy

    finally:
        conn.close()