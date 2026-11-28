import re
import time
import math

REORDER_SELECTION_TTL = 300

from app.services.personalized_reorder_service import (
    get_reorder_recommendations
)


ORDINALS = {
    "first": 1,
    "second": 2,
    "third": 3,
    "fourth": 4,
    "fifth": 5,
    "sixth": 6,
    "seventh": 7,
    "eighth": 8,
    "ninth": 9,
    "tenth": 10
}


def extract_reorder_selection(message):

    text = " ".join(
        message.casefold().strip().rstrip(".?!").split()
    )

    match = re.fullmatch(
        r"(?:please )?reorder (?:the )?"
        r"(?:number |option )?"
        r"([0-9]{1,3}|first|second|third|fourth|fifth|"
        r"sixth|seventh|eighth|ninth|tenth)"
        r"(?: one)?",
        text
    )

    if match is None:
        return None

    value = match.group(1)

    if value in ORDINALS:
        return ORDINALS[value]

    return int(value)


def build_reorder_snapshot(customer_id):

    result = get_reorder_recommendations(customer_id)

    created_at = time.time()

    return [
        {
            "product_id": item["product_id"],
            "product_name": item["product_name"],
            "purchase_count": item["purchase_count"],
            "last_purchase_date": item["last_purchase_date"],
            "previous_quantity": item["previous_quantity"],
            "created_at": created_at
        }
        for item in result["recommendations"]
    ]


def resolve_reorder_selection(
    customer_id,
    snapshot,
    selection
):

    if not snapshot:
        raise ValueError(
            "Please ask to see your previous medicines first."
        )

    if not is_reorder_snapshot_valid(snapshot):

        raise ValueError(
            "Your previous medicine list has expired. "
            "Please ask to see your previous medicines again."
        )

    if type(selection) is not int:
        raise ValueError("Invalid product selection.")

    if not 1 <= selection <= len(snapshot):
        raise ValueError(
            "Please select a valid product number."
        )

    selected = snapshot[selection - 1]

    current = get_reorder_recommendations(
        customer_id,
        limit=50
    )

    for item in current["recommendations"]:

        if (
            item["product_id"] == selected["product_id"]
            and item["product_name"] == selected["product_name"]
        ):

            return item

    raise ValueError(
        "This product is no longer eligible for reordering. "
        "Please request an updated recommendation list."
    )



def is_reorder_snapshot_valid(snapshot):

    if not isinstance(snapshot, list) or not snapshot:
        return False

    now = time.time()

    for item in snapshot:

        if not isinstance(item, dict):
            return False

        created_at = item.get("created_at")

        if type(created_at) not in (int, float):
            return False

        if not math.isfinite(created_at):
            return False

        age = now - created_at

        if age < 0 or age >= REORDER_SELECTION_TTL:
            return False

    return True