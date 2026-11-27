import re
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH = BASE_DIR / "data" / "pharmagent.db"

MAX_CANDIDATES = 5


def normalize_name(name: str) -> str:

    name = name.casefold()

    name = re.sub(
        r"(?<=\d)\s*(mcg|mg|ml|iu|g)\b",
        r" \1",
        name
    )

    return re.sub(
        r"[^a-z0-9]+",
        " ",
        name
    ).strip()


def _candidate(product, method):
    return {
        "product_id": product["product_id"],
        "product_name": product["product_name"],
        "match_method": method
    }


def _resolve_product(products, aliases, medicine_name):

    query = normalize_name(medicine_name)
    query_tokens = set(query.split())

    normalized_products = [
        (p, normalize_name(p["product_name"]))
        for p in products
    ]
        # Extract strength and dosage-form constraints from the query.
    strength_match = re.search(
        r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|%|iu)\b",
        query
    )

    requested_strength = (
        normalize_name(strength_match.group())
        if strength_match else None
    )

    dosage_forms = {
        "tablet", "tablets", "tablette", "tabletten",
        "capsule", "capsules", "kapsel", "kapseln",
        "syrup", "sirup", "suspension",
        "injection", "cream",
        "ointment", "drops"
    }

    form_aliases = {
        "tablets": "tablet",
        "tablette": "tablet",
        "tabletten": "tablet",
        "capsules": "capsule",
        "kapsel": "capsule",
        "kapseln": "capsule",
        "sirup": "syrup"
    }

    requested_forms = {
        form_aliases.get(token, token)
        for token in query_tokens
        if token in dosage_forms
    }

    constrained_products = []

    for product, name in normalized_products:

        product_tokens = set(name.split())

        # Check medicine strength when specified
        if requested_strength:

            product_strengths = re.findall(
                r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|%|iu)\b",
                name
            )

            normalized_strengths = {
                normalize_name(s)
                for s in product_strengths
            }

            if requested_strength not in normalized_strengths:
                continue

        # Check dosage form independently of strength
        product_forms = {
            form_aliases.get(token, token)
            for token in product_tokens
            if token in dosage_forms
        }

        if requested_forms and not requested_forms.intersection(product_forms):
            continue

        constrained_products.append((product, name))

    if requested_strength or requested_forms:
        normalized_products = constrained_products

    # 1. Exact product-name matching
    exact = [
        p for p, name in normalized_products
        if name == query
    ]

    if len(exact) == 1:
        return exact[0], "EXACT", []

    if len(exact) > 1:
        return None, None, [
            _candidate(p, "EXACT") for p in exact[:MAX_CANDIDATES]
        ]


    # Exact matching after normalizing dosage-form aliases.

    def canonical_name(value):

        return " ".join(
            form_aliases.get(token, token)
            for token in value.split()
        )

    canonical_query = canonical_name(query)

    canonical_matches = [
        product
        for product, name in normalized_products
        if canonical_name(name) == canonical_query
    ]

    if len(canonical_matches) == 1:

        return canonical_matches[0], "NORMALIZED", []

    if len(canonical_matches) > 1:

        return None, None, [
            _candidate(product, "NORMALIZED")
            for product in canonical_matches[:MAX_CANDIDATES]
        ]

    # 2. Specific product matching using all supplied tokens
    # Strength and dosage-form tokens must match.
    # 2. Partial matching with normalized dosage forms

    partial = []

    normalized_query_tokens = {
        form_aliases.get(token, token)
        for token in query_tokens
    }

    for product, name in normalized_products:

        product_tokens = {
            form_aliases.get(token, token)
            for token in name.split()
        }

        if (
            normalized_query_tokens
            and normalized_query_tokens.issubset(product_tokens)
        ):
            partial.append(product)

    if len(partial) == 1:
        return partial[0], "PARTIAL", []

    if len(partial) > 1:
        return None, None, [
            _candidate(p, "PARTIAL") for p in partial[:MAX_CANDIDATES]
        ]

    # 3. Exact alias matching
    # 3. Exact alias matching with product constraints

    alias_matches = {}

    eligible_products = {
        product["product_id"]: product
        for product, _ in normalized_products
    }

    for alias in aliases:

        pid = alias["product_id"]

        if pid not in eligible_products:
            continue

        if normalize_name(alias["alias"]) == query:

            alias_matches[pid] = eligible_products[pid]

    if len(alias_matches) == 1:

        product = next(iter(alias_matches.values()))

        return product, "ALIAS", []

    if len(alias_matches) > 1:

        return None, None, [
            _candidate(product, "ALIAS")
            for product in list(
                alias_matches.values()
            )[:MAX_CANDIDATES]
        ]
        # 4. No verified medicine identity match.
    # Similar spelling does not establish medicine equivalence.
    return None, None, []


def check_inventory(medicine_name: str, quantity: int):

    if not medicine_name or not medicine_name.strip():
        raise ValueError("Medicine name cannot be empty.")

    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                m.product_id,
                m.product_name,
                i.stock_quantity,
                COALESCE(i.inventory_source, 'UNKNOWN') AS inventory_source
            FROM medicines m
            LEFT JOIN inventory i
                ON m.product_id = i.product_id
            WHERE m.is_active = 1
        """)

        products = cursor.fetchall()

        cursor.execute("""
            SELECT
                a.product_id,
                a.alias
            FROM medicine_aliases a
            JOIN medicines m ON m.product_id = a.product_id
            WHERE m.is_active = 1
        """)

        aliases = cursor.fetchall()

        medicine, match_method, candidates = _resolve_product(
            products, aliases, medicine_name
        )

        if medicine is None:

            status = "AMBIGUOUS" if candidates else "NOT_FOUND"

            return {
                "product_id": None,
                "product_name": None,
                "requested_quantity": quantity,
                "available_quantity": None,
                "inventory_source": "UNKNOWN",
                "status": status,
                "message": (
                    "Multiple possible medicines found. "
                    "Please specify the strength and dosage form."
                    if candidates
                    else "Medicine not found in catalog."
                ),
                "match_method": None,
                "candidates": candidates
            }

        stock = medicine["stock_quantity"]
        source = medicine["inventory_source"]

        base_result = {
            "product_id": medicine["product_id"],
            "product_name": medicine["product_name"],
            "requested_quantity": quantity,
            "available_quantity": None,
            "inventory_source": "UNKNOWN",
            "match_method": match_method,
            "candidates": []
        }

        if stock is None or stock < 0:
            return {
                **base_result,
                "status": "UNKNOWN",
                "message": "Stock information is unavailable or invalid."
            }

        if source not in ("REAL", "SIMULATED"):
            return {
                **base_result,
                "available_quantity": stock,
                "status": "UNKNOWN",
                "message": "Inventory source is not verified."
            }

        if stock >= quantity:
            status = "AVAILABLE"
            message = "Requested quantity is available."
        else:
            status = "INSUFFICIENT_STOCK"
            message = "Requested quantity exceeds available stock."

        return {
            **base_result,
            "available_quantity": stock,
            "inventory_source": source,
            "status": status,
            "message": message
        }

    except sqlite3.Error:
        return {
            "product_id": None,
            "product_name": None,
            "requested_quantity": quantity,
            "available_quantity": None,
            "inventory_source": "UNKNOWN",
            "status": "UNKNOWN",
            "message": "Inventory database is temporarily unavailable.",
            "match_method": None,
            "candidates": []
        }

    finally:
        conn.close()


def check_inventory_by_product_id(product_id: int, quantity: int):

    if product_id <= 0:
        raise ValueError("Product ID must be valid.")

    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                m.product_id,
                m.product_name,
                i.stock_quantity,
                COALESCE(i.inventory_source, 'UNKNOWN') AS inventory_source
            FROM medicines m
            LEFT JOIN inventory i
                ON m.product_id = i.product_id
            WHERE m.product_id = ?
            AND m.is_active = 1
        """, (product_id,))

        medicine = cursor.fetchone()

        if medicine is None:
            return {
                "product_id": product_id,
                "product_name": None,
                "requested_quantity": quantity,
                "available_quantity": None,
                "inventory_source": "UNKNOWN",
                "status": "NOT_FOUND",
                "message": "Product not found or inactive."
            }

        stock = medicine["stock_quantity"]
        source = medicine["inventory_source"]

        base_result = {
            "product_id": medicine["product_id"],
            "product_name": medicine["product_name"],
            "requested_quantity": quantity,
            "available_quantity": stock,
            "inventory_source": source
        }

        if stock is None or stock < 0:
            return {
                **base_result,
                "status": "UNKNOWN",
                "message": "Stock information is unavailable or invalid."
            }

        if source not in ("REAL", "SIMULATED"):
            return {
                **base_result,
                "status": "UNKNOWN",
                "message": "Inventory source is not verified."
            }

        if stock >= quantity:
            return {
                **base_result,
                "status": "AVAILABLE",
                "message": "Requested quantity is available."
            }

        return {
            **base_result,
            "status": "INSUFFICIENT_STOCK",
            "message": "Requested quantity exceeds available stock."
        }

    except sqlite3.Error:
        return {
            "product_id": product_id,
            "product_name": None,
            "requested_quantity": quantity,
            "available_quantity": None,
            "inventory_source": "UNKNOWN",
            "status": "UNKNOWN",
            "message": "Inventory database is temporarily unavailable."
        }

    finally:
        conn.close()