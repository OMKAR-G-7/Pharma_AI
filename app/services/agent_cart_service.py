from uuid import uuid4

from app.services.cart_service import get_cart, get_connection
from app.services.inventory_service import check_inventory_by_product_id


def add_agent_selected_product(
    customer_id: str,
    product_id: int,
    product_name: str,
    quantity: int,
    action_id: str
):
    """
    Add a confirmed medicine to the customer's cart.

    Guarantees:
    - Customer-specific cart
    - Exact product verification
    - Inventory recheck
    - Atomic cart insertion
    - Database-backed duplicate protection
    """

    if not customer_id:
        raise ValueError("Customer authentication required.")

    if not action_id or not action_id.strip():
        raise ValueError("Action ID is required.")

    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    if product_id <= 0:
        raise ValueError("Invalid product ID.")

    with get_connection() as conn:

        # Acquire write lock before checking idempotency.
        conn.execute("BEGIN IMMEDIATE")

        cursor = conn.cursor()

        # 1. Check whether this action was already completed.
        cursor.execute(
            """
            SELECT customer_id, cart_id, product_id, quantity
            FROM agent_cart_actions
            WHERE action_id = ?
            """,
            (action_id,)
        )

        previous_action = cursor.fetchone()

        if previous_action is not None:

            if (
                previous_action["customer_id"] != customer_id
                or previous_action["product_id"] != product_id
                or previous_action["quantity"] != quantity
            ):
                raise ValueError(
                    "Action ID was previously used for a different request."
                )

            return {
                "cart_id": previous_action["cart_id"],
                "product_id": product_id,
                "product_name": product_name,
                "quantity_added": 0,
                "already_processed": True,
                "cart": get_cart(previous_action["cart_id"])
            }

        # 2. Verify the exact selected product and inventory.
        inventory = check_inventory_by_product_id(
            product_id=product_id,
            quantity=quantity
        )

        if inventory["status"] != "AVAILABLE":
            raise ValueError(
                "Selected medicine is not available "
                "in the requested quantity."
            )

        if inventory["product_name"] != product_name:
            raise ValueError(
                "Selected product does not match inventory."
            )

        # 3. Find the customer's active cart.
        cursor.execute(
            """
            SELECT cart_id
            FROM carts
            WHERE customer_id = ?
              AND status = 'ACTIVE'
            ORDER BY created_at DESC, cart_id DESC
            LIMIT 1
            """,
            (customer_id,)
        )

        cart = cursor.fetchone()

        if cart:
            cart_id = cart["cart_id"]

        else:
            cursor.execute(
                """
                INSERT INTO carts (customer_id, cart_name)
                VALUES (?, ?)
                """,
                (customer_id, "My Cart")
            )

            cart_id = cursor.lastrowid

        # Validate cumulative cart quantity.

        existing_item = conn.execute("""
            SELECT quantity
            FROM cart_items
            WHERE cart_id = ?
              AND product_id = ?
        """, (
            cart_id,
            product_id
        )).fetchone()

        existing_quantity = (
            existing_item["quantity"]
            if existing_item
            else 0
        )

        total_requested_quantity = (
            existing_quantity + quantity
        )

        cumulative_inventory = check_inventory_by_product_id(
            product_id=product_id,
            quantity=total_requested_quantity
        )

        if cumulative_inventory["status"] != "AVAILABLE":

            raise ValueError(
                "The requested quantity, combined with "
                "the quantity already in your cart, "
                "exceeds available inventory."
            )

        # 4. Add the product to the cart.
        cursor.execute(
            """
            INSERT INTO cart_items (
                cart_id,
                product_id,
                quantity
            )
            VALUES (?, ?, ?)
            ON CONFLICT(cart_id, product_id)
            DO UPDATE SET
                quantity = quantity + excluded.quantity
            """,
            (cart_id, product_id, quantity)
        )

        cursor.execute(
            """
            UPDATE carts
            SET updated_at = CURRENT_TIMESTAMP
            WHERE cart_id = ?
            """,
            (cart_id,)
        )

        # 5. Record the action in the same transaction.
        cursor.execute(
            """
            INSERT INTO agent_cart_actions (
                action_id,
                customer_id,
                cart_id,
                product_id,
                quantity
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                action_id,
                customer_id,
                cart_id,
                product_id,
                quantity
            )
        )

        # Commit cart insertion and action record together.
        conn.commit()

    return {
        "cart_id": cart_id,
        "product_id": product_id,
        "product_name": product_name,
        "quantity_added": quantity,
        "already_processed": False,
        "cart": get_cart(cart_id)
    }



def add_agent_selected_products(
    customer_id: str,
    items: list[dict]
):
    """
    Add confirmed medicines in one atomic transaction.

    All items succeed or all changes are rolled back.
    """

    from contextlib import closing

    if not customer_id:
        raise ValueError("Customer authentication required.")

    if not items:
        raise ValueError("No medicines were selected.")

    action_ids = set()
    combined = {}

    for item in items:

        product_id = item["product_id"]
        product_name = item["product_name"]
        quantity = item["quantity"]
        action_id = item["action_id"]

        if type(product_id) is not int or product_id <= 0:
            raise ValueError("Invalid product ID.")

        if type(quantity) is not int or quantity <= 0:
            raise ValueError("Invalid medicine quantity.")

        if not product_name:
            raise ValueError("Product name is required.")

        if not action_id or not action_id.strip():
            raise ValueError("Action ID is required.")

        if action_id in action_ids:
            raise ValueError("Duplicate action identifier.")

        action_ids.add(action_id)

        if product_id not in combined:

            combined[product_id] = {
                "product_name": product_name,
                "quantity": 0
            }

        if (
            combined[product_id]["product_name"]
            != product_name
        ):
            raise ValueError("Inconsistent product names.")

        combined[product_id]["quantity"] += quantity

    with closing(get_connection()) as conn, conn:

        conn.execute("BEGIN IMMEDIATE")

        previous_actions = []

        # Check whether this request was already processed.

        for item in items:

            previous = conn.execute("""
                SELECT
                    customer_id,
                    cart_id,
                    product_id,
                    quantity
                FROM agent_cart_actions
                WHERE action_id = ?
            """, (
                item["action_id"],
            )).fetchone()

            if previous is not None:

                if (
                    previous["customer_id"] != customer_id
                    or previous["product_id"] != item["product_id"]
                    or previous["quantity"] != item["quantity"]
                ):
                    raise ValueError(
                        "Action identifier belongs to "
                        "a different request."
                    )

                previous_actions.append(previous)

        if previous_actions:

            if len(previous_actions) != len(items):
                raise ValueError(
                    "This request was partially processed earlier. "
                    "Please review your cart before ordering again."
                )

            cart_ids = {
                row["cart_id"]
                for row in previous_actions
            }

            if len(cart_ids) != 1:
                raise ValueError(
                    "Previous actions belong to different carts."
                )

            cart_id = next(iter(cart_ids))

            active_cart = conn.execute("""
                SELECT cart_id
                FROM carts
                WHERE cart_id = ?
                  AND customer_id = ?
                  AND status = 'ACTIVE'
            """, (
                cart_id,
                customer_id
            )).fetchone()

            if active_cart is None:
                raise ValueError(
                    "This request was already processed "
                    "in a previous cart."
                )

            return {
                "cart_id": cart_id,
                "already_processed": True,
                "items_processed": len(items)
            }

        # Find or create the customer's active cart.

        cart = conn.execute("""
            SELECT cart_id
            FROM carts
            WHERE customer_id = ?
              AND status = 'ACTIVE'
            ORDER BY created_at DESC, cart_id DESC
            LIMIT 1
        """, (
            customer_id,
        )).fetchone()

        if cart:

            cart_id = cart["cart_id"]

        else:

            cursor = conn.execute("""
                INSERT INTO carts (
                    customer_id,
                    cart_name
                )
                VALUES (?, ?)
            """, (
                customer_id,
                "My Cart"
            ))

            cart_id = cursor.lastrowid

        # Validate every medicine before adding any item.

        for product_id, item in combined.items():

            existing = conn.execute("""
                SELECT quantity
                FROM cart_items
                WHERE cart_id = ?
                  AND product_id = ?
            """, (
                cart_id,
                product_id
            )).fetchone()

            existing_quantity = (
                existing["quantity"]
                if existing
                else 0
            )

            required_quantity = (
                existing_quantity + item["quantity"]
            )

            inventory = check_inventory_by_product_id(
                product_id=product_id,
                quantity=required_quantity
            )

            if inventory["status"] != "AVAILABLE":

                raise ValueError(
                    f"{item['product_name']} is not available "
                    f"in the required quantity of "
                    f"{required_quantity}."
                )

            if (
                inventory["product_name"]
                != item["product_name"]
            ):

                raise ValueError(
                    "Selected product does not match inventory."
                )

        # All medicines passed validation.
        # Apply every cart change inside the same transaction.

        for product_id, item in combined.items():

            conn.execute("""
                INSERT INTO cart_items (
                    cart_id,
                    product_id,
                    quantity
                )
                VALUES (?, ?, ?)
                ON CONFLICT(cart_id, product_id)
                DO UPDATE SET
                    quantity = quantity + excluded.quantity
            """, (
                cart_id,
                product_id,
                item["quantity"]
            ))

        # Record every action in the same transaction.

        for item in items:

            conn.execute("""
                INSERT INTO agent_cart_actions (
                    action_id,
                    customer_id,
                    cart_id,
                    product_id,
                    quantity
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                item["action_id"],
                customer_id,
                cart_id,
                item["product_id"],
                item["quantity"]
            ))

        conn.execute("""
            UPDATE carts
            SET updated_at = CURRENT_TIMESTAMP
            WHERE cart_id = ?
        """, (
            cart_id,
        ))

    return {
        "cart_id": cart_id,
        "already_processed": False,
        "items_processed": len(items)
    }