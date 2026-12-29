from app.agents.reorder_agent import reorder_agent

from app.services.reorder_selection_service import (
    extract_reorder_selection,
    build_reorder_snapshot,
    resolve_reorder_selection,
    is_reorder_snapshot_valid
)

from app.services.confirmation_service import (
    stamp_confirmation
)


def process_reorder_request(
    message,
    customer_id,
    previous_state,
    previous_pending
):

    previous_stage = previous_pending.get("stage")

    selection = extract_reorder_selection(message)

    is_listing = reorder_agent.matches(message)

    if not is_listing and selection is None:
        return None

    result = {
        "pending_order": previous_pending or None,
        "reorder_snapshot": previous_state.get(
            "reorder_snapshot"
        )
    }

    if is_listing:

        snapshot = build_reorder_snapshot(customer_id)

        result["reorder_snapshot"] = snapshot

        result["response"] = reorder_agent.build_response(
            snapshot
        )

        return result

    # Never replace an unfinished confirmation.

    if previous_stage not in {
        None,
        "ADDED_TO_CART"
    }:

        result["response"] = (
            "Please complete or cancel your current "
            "request before starting another reorder."
        )

        return result

    try:

        selected = resolve_reorder_selection(
            customer_id=customer_id,
            snapshot=result["reorder_snapshot"],
            selection=selection
        )

    except ValueError as error:

        if not is_reorder_snapshot_valid(
            result["reorder_snapshot"]
        ):
            result["reorder_snapshot"] = None

        result["response"] = str(error)

        return result

    pending = {
        "stage": "SELECT_QUANTITY",

        "medicine": selected["product_name"],

        "product_name": selected["product_name"],

        "product_id": selected["product_id"],

        "reorder_product_id": selected["product_id"],

        "quantity": None
    }

    result["pending_order"] = stamp_confirmation(
        pending,
        previous_pending
    )

    result["reorder_snapshot"] = None

    result["response"] = (
        f"You selected {selected['product_name']}.\n\n"
        f"Previously ordered quantity: "
        f"{selected['previous_quantity']}.\n\n"
        "How many units would you like to order now?"
    )

    return result