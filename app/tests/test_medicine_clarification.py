from app.services.inventory_service import check_inventory

from app.services.medicine_clarification_service import (
    build_clarification_response
)


def test_clarification():

    medicines = [
        "Paracetamol tablets",
        "Paracetamol 500 mg Tablet",
        "Paracetamol 650 mg Tablet"
    ]

    for medicine in medicines:

        result = check_inventory(
            medicine_name=medicine,
            quantity=2
        )

        print("\nUSER REQUEST:", medicine)
        print("INVENTORY STATUS:", result["status"])

        if result["status"] == "AMBIGUOUS":

            response = build_clarification_response(
                medicine_name=medicine,
                candidates=result["candidates"]
            )

            print("AGENT RESPONSE:\n", response)

        else:
            print(
                "MATCHED PRODUCT:",
                result.get("product_name")
            )


if __name__ == "__main__":
    test_clarification()