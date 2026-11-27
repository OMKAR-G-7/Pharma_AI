from app.services.inventory_service import check_inventory


test_cases = [
    ("Mucosolvan 1 mal täglich Retardkapseln", 1),
    ("mucosolvan", 1),
    ("Mucosolvn", 1),
    ("Nurofen 200 mg Schmelztabletten Lemon", 1),
    ("Nurofen", 1),
    ("Paracetamol 500 mg", 1),
    ("UnknownMedicine123", 1),
]


for medicine, quantity in test_cases:

    print("\n" + "=" * 60)
    print("INPUT:", medicine)

    result = check_inventory(medicine, quantity)

    print("STATUS:", result["status"])
    print("PRODUCT:", result["product_name"])
    print("MATCH:", result.get("match_method"))
    print("CANDIDATES:", result.get("candidates"))
    print("MESSAGE:", result["message"])