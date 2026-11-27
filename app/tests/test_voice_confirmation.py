from unittest.mock import patch

from langchain_core.messages import HumanMessage

from app.agents import chat_agent


CUSTOMER_ID = "VOICE_TEST_CUSTOMER"

CONFIG = {
    "configurable": {
        "customer_id": CUSTOMER_ID,
        "source": "voice",
        "thread_id": "voice_confirmation_test"
    }
}


ITEMS = [
    {
        "product_id": 1435155,
        "product_name": "DEMO Paracetamol 500 mg Tablet",
        "quantity": 2,
        "action_id": "voice-test-action-1"
    },
    {
        "product_id": 1435255,
        "product_name": "DEMO Prescription Medicine 250 mg Tablet",
        "quantity": 1,
        "action_id": "voice-test-action-2"
    }
]


def make_state(message, items=None):

    selected_items = ITEMS if items is None else items

    return {
        "messages": [
            HumanMessage(content=message)
        ],
        "pending_order": {
            "stage": "CONFIRM_VOICE_ORDER",
            "medicine": ITEMS[0]["product_name"],
            "quantity": 2,
            "items": selected_items
        },
        "intent": None,
        "extracted_order": None,
        "inventory_result": None,
        "order_validation": None,
        "response": None
    }

def run_tests():

    with patch.object(
        chat_agent,
        "add_agent_selected_products",
        return_value={
            "cart_id": 100,
            "already_processed": False
        }
    ) as add_products:

        result = chat_agent.clarification_handler(
            make_state("no"),
            CONFIG
        )

        assert result["pending_order"] is None
        add_products.assert_not_called()

        print("PASS: Voice order cancellation")

        result = chat_agent.clarification_handler(
            make_state("maybe"),
            CONFIG
        )

        add_products.assert_not_called()

        assert "confirm" in result["response"].lower()

        print("PASS: Unclear confirmation blocked")

        result = chat_agent.clarification_handler(
            make_state("yes", ITEMS[:1]),
            CONFIG
        )

        add_products.assert_called_once_with(
            customer_id=CUSTOMER_ID,
            items=ITEMS[:1]
        )

        assert (
            result["pending_order"]["stage"]
            == "ADDED_TO_CART"
        )

        print("PASS: Single medicine confirmation")

        add_products.reset_mock()

        result = chat_agent.clarification_handler(
            make_state("yes"),
            CONFIG
        )

        add_products.assert_called_once_with(
            customer_id=CUSTOMER_ID,
            items=ITEMS
        )

        print("PASS: Multiple medicines use one atomic call")

        add_products.reset_mock()

        result = chat_agent.clarification_handler(
            make_state("yes", []),
            CONFIG
        )

        add_products.assert_not_called()

        assert result["pending_order"] is None

        print("PASS: Empty confirmation rejected")

        add_products.side_effect = ValueError(
            "Insufficient stock"
        )

        result = chat_agent.clarification_handler(
            make_state("yes"),
            CONFIG
        )

        assert result["pending_order"] is None

        assert (
            "insufficient stock"
            in result["response"].lower()
        )

        print("PASS: Inventory rejection handled")

        add_products.reset_mock()

        add_products.side_effect = RuntimeError(
            "Simulated database failure"
        )

        result = chat_agent.clarification_handler(
            make_state("yes"),
            CONFIG
        )

        assert "retry" in result["response"].lower()

        print("PASS: Interrupted request handled")

        add_products.reset_mock()
        add_products.side_effect = None

        state = make_state("yes")

        chat_agent.clarification_handler(state, CONFIG)

        first_calls = add_products.call_args_list.copy()

        add_products.reset_mock()

        chat_agent.clarification_handler(state, CONFIG)

        assert first_calls == add_products.call_args_list

        print("PASS: Retry preserves action identifiers")

        add_products.return_value = {
            "cart_id": 100,
            "already_processed": True
        }

        result = chat_agent.clarification_handler(
            make_state("yes"),
            CONFIG
        )

        assert "already processed" in result["response"].lower()

        print("PASS: Duplicate request response")

    print("\nALL ATOMIC VOICE CONFIRMATION TESTS PASSED")


if __name__ == "__main__":

    run_tests()