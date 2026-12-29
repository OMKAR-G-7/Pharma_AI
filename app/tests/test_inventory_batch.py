from app.agents.inventory_agent import (
    run_inventory_agent,
    run_inventory_agent_batch
)


def test_single_medicine():
    result = run_inventory_agent(
        medicine_name="DEMO Paracetamol 500 mg Tablet",
        quantity=2
    )

    print(result.model_dump())


def test_multiple_medicines():
    result = run_inventory_agent_batch([
        {
            "medicine": "DEMO Paracetamol 500 mg Tablet",
            "quantity": 2
        },
        {
            "medicine": "DEMO Cetirizine 10 mg Tablet",
            "quantity": 3
        },
        {
            "medicine": "UnknownMedicine123",
            "quantity": 1
        }
    ])

    print(result.model_dump())

    assert result.total_items == 3
    assert len(result.results) == 3


if __name__ == "__main__":
    test_single_medicine()
    test_multiple_medicines()