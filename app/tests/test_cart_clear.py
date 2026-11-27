from app.tests.test_utils import create_test_customer

from app.services.cart_service import (
    create_cart,
    add_to_cart,
    get_cart,
    clear_cart,
    get_cart_snapshot
)


customer_id = create_test_customer()
other_customer = create_test_customer()

cart_id = create_cart(customer_id)

PRODUCT_ID = 1435155

add_to_cart(cart_id, PRODUCT_ID, 2)

# Test unauthorized clearing

try:
    clear_cart(cart_id, other_customer)
except ValueError:
    print("PASS: Unauthorized clearing rejected")
else:
    raise AssertionError("Unauthorized clearing accepted")

assert len(get_cart(cart_id)["items"]) == 1

# Test stale confirmation snapshot

snapshot = get_cart_snapshot(get_cart(cart_id))

add_to_cart(cart_id, PRODUCT_ID, 1)

try:
    clear_cart(
        cart_id,
        customer_id,
        expected_items=snapshot
    )
except ValueError:
    print("PASS: Stale snapshot rejected")
else:
    raise AssertionError("Stale snapshot accepted")

assert get_cart(cart_id)["items"][0]["quantity"] == 3

# Test agent clearing with valid snapshot

snapshot = get_cart_snapshot(get_cart(cart_id))

result = clear_cart(
    cart_id,
    customer_id,
    expected_items=snapshot
)

assert result["removed_items"] == 1
assert get_cart(cart_id)["items"] == []

print("PASS: Agent cart clearing")

# Test manual clearing

add_to_cart(cart_id, PRODUCT_ID, 2)

result = clear_cart(cart_id, customer_id)

assert result["removed_items"] == 1
assert get_cart(cart_id)["items"] == []

print("PASS: Manual cart clearing")

# Test empty cart

result = clear_cart(cart_id, customer_id)

assert result["removed_items"] == 0

print("PASS: Empty cart clearing")

print("\nALL CART CLEAR TESTS PASSED")