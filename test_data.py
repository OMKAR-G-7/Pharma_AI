from app.services.data_loader import (
    load_products,
    load_customer_history,
    search_medicine,
    get_customer_history,
    get_all_customers
)


print("\n========== PRODUCT DATA ==========")

products = load_products()

print("Total Products:", len(products))

print("Columns:", products.columns.tolist())

print("\nFirst 5 Products:")

print(
    products[
        ["product id", "product name", "price rec"]
    ].head()
)


print("\n========== CUSTOMER HISTORY ==========")

history = load_customer_history()

print("Total Records:", len(history))

print("Columns:", history.columns.tolist())


print("\n========== MEDICINE SEARCH ==========")

result = search_medicine("Mucosolvan")

for medicine in result:
    print(medicine)


print("\n========== CUSTOMER SEARCH ==========")

customers = get_all_customers()

print("Customers:", customers)

if customers:

    customer_history = get_customer_history(customers[0])

    print(customer_history)