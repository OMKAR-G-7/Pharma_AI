from app.agents.chat_agent import run_chat_agent


def main():

    message = input("You: ")

    result = run_chat_agent(message)

    print("\nIntent:")
    print(
        result["intent"].model_dump_json(
            indent=2
        )
    )

    print("\nResponse:")
    print(result["response"])

    if result["extracted_order"]:

        print("\nExtracted Order:")

        print(
            result["extracted_order"].model_dump_json(
                indent=2
            )
        )


if __name__ == "__main__":
    main()