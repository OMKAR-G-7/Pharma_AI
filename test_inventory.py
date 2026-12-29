from app.agents.inventory_agent import run_inventory_agent


def main():

    medicine = input("Medicine name: ")

    quantity = int(input("Requested quantity: "))

    result = run_inventory_agent(
        medicine,
        quantity
    )

    print("\n========== INVENTORY RESULT ==========")

    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()