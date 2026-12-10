from app.services.inventory_service import _resolve_product


PRODUCTS = [
    {
        "product_id": 1,
        "product_name": "DEMO Paracetamol 500 mg Tablet"
    },
    {
        "product_id": 2,
        "product_name": "DEMO Paracetamol 650 mg Tablet"
    },
    {
        "product_id": 3,
        "product_name": "DEMO Sitagliptin 100 mg Tablet"
    },
    {
        "product_id": 4,
        "product_name": "DEMO Cetirizine 10 mg Tablet"
    }
]


ALIASES = [
    {"product_id": 1, "alias": "Paracetamol"},
    {"product_id": 2, "alias": "Paracetamol"},
    {"product_id": 4, "alias": "Cetirizine"}
]


def resolve(query):

    return _resolve_product(
        PRODUCTS,
        ALIASES,
        query
    )


def run_tests():

    print("\n===== MEDICINE MATCHING SAFETY =====\n")

    product, method, candidates = resolve(
        "DEMO Testamine 100 mg Tablet"
    )

    assert product is None
    assert not candidates

    print("PASS: Unknown medicine cannot match Sitagliptin")

    product, method, candidates = resolve(
        "DEMO Paracetamol 500 mg Tablet"
    )

    assert product["product_id"] == 1
    assert method == "EXACT"

    print("PASS: Exact medicine matching")

    product, method, candidates = resolve(
        "Paracetamol"
    )

    assert product is None
    assert len(candidates) == 2

    print("PASS: Ambiguous strength requires clarification")

    product, method, candidates = resolve(
        "Paracetamol 650 mg tablets"
    )

    assert product["product_id"] == 2

    print("PASS: Correct strength selected")

    product, method, candidates = resolve(
        "Cetirizine tablets"
    )

    assert product["product_id"] == 4

    print("PASS: Correct dosage form selected")

    product, method, candidates = resolve(
        "Cetirizine 500 mg tablets"
    )

    assert product is None
    assert not candidates

    print("PASS: Incorrect strength rejected")

    product, method, candidates = resolve(
        "Cetirizine capsules"
    )

    assert product is None
    assert not candidates

    print("PASS: Incorrect dosage form rejected")

    for query in [
        "Dolo",
        "Dolo 650",
        "UnknownMedicineXYZ"
    ]:

        product, method, candidates = resolve(query)

        assert product is None
        assert not candidates

        print(f"PASS: Unverified medicine rejected: {query}")

    print("\nALL 10 MEDICINE SAFETY TESTS PASSED")


if __name__ == "__main__":
    run_tests()