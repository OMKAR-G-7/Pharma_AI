# Configure Unicode-safe test output
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from unittest.mock import patch

from langchain_core.messages import HumanMessage

from app.agents import chat_agent
from app.services.language_service import (
    normalize_multilingual_command
)


def run_tests():

    cases = [
        ("No.", "no"),
        ("Yes.", "yes"),
        ("No thanks.", "no thanks"),
        ("YES!", "yes"),
        ("Nothing else.", "nothing else"),
        ("Cancel.", "cancel"),
        ("नहीं।", "no"),
        ("haan", "yes")
    ]

    for message, expected in cases:

        result = normalize_multilingual_command(
            message,
            stage="ADDED_TO_CART"
        )

        assert result == expected, (
            f"{message!r}: expected {expected!r}, "
            f"received {result!r}"
        )

        print(f"PASS: {message} -> {result}")

    config = {
        "configurable": {
            "customer_id": "TEST_CUSTOMER",
            "source": "voice"
        }
    }

    state = {
        "messages": [
            HumanMessage(content="No.")
        ],
        "pending_order": {
            "stage": "ADDED_TO_CART",
            "cart_id": 1,
            "product_id": 1435155,
            "medicine": "DEMO Paracetamol 500 mg Tablet",
            "quantity": 2
        }
    }

    result = chat_agent.clarification_handler(
        state,
        config
    )

    assert (
        result["pending_order"]["stage"]
        == "ASK_CHECKOUT"
    )

    print("PASS: Spoken No advances to checkout")

    orders = [
        "I need two DEMO Paracetamol 500 mg tablets.",
        "I want 2 DEMO Paracetamol tablets.",
        "Add three DEMO Paracetamol tablets.",
        "Buy 2 DEMO Paracetamol tablets."
    ]

    with patch.object(
        chat_agent,
        "intent_llm"
    ) as mock_llm:

        for message in orders:

            result = chat_agent.classify_intent({
                "messages": [
                    HumanMessage(content=message)
                ]
            })

            assert result["intent"].intent == "ORDER"

            print(f"PASS: Direct intent - {message}")

        mock_llm.invoke.assert_not_called()

        print("PASS: Unnecessary LLM calls avoided")

        chat_agent.classify_intent({
            "messages": [
                HumanMessage(
                    content=(
                        "I need two DEMO Paracetamol "
                        "tablets for fever."
                    )
                )
            ]
        })

        mock_llm.invoke.assert_called_once()

        print("PASS: Medical context retains LLM routing")

    print("\nALL VOICE FOLLOW-UP TESTS PASSED")


if __name__ == "__main__":

    run_tests()