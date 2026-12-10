from app.services.cart_service import (
    create_cart,
    get_customer_carts,
    add_to_cart,
    get_cart,
    update_cart_quantity,
    remove_from_cart
)


CUSTOMER_ID = "PAT001"
PRODUCT_ID = 1204782


# Create two separate carts
cart1 = create_cart(CUSTOMER_ID, "Monthly Medicines")
cart2 = create_cart(CUSTOMER_ID, "Emergency Medicines")

print("Created carts:", cart1, cart2)


# Add medicines
add_to_cart(cart1, PRODUCT_ID, 2)
add_to_cart(cart2, PRODUCT_ID, 1)

# List customer carts
print("\nCUSTOMER CARTS")
print(get_customer_carts(CUSTOMER_ID))

# View first cart
print("\nCART DETAILS")
print(get_cart(cart1))

# Update quantity
update_cart_quantity(cart1, PRODUCT_ID, 5)

print("\nUPDATED CART")
print(get_cart(cart1))

# Remove medicine from second cart
remove_from_cart(cart2, PRODUCT_ID)

print("\nSECOND CART")
print(get_cart(cart2))