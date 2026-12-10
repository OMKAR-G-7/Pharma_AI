import re


STRENGTH_PATTERN = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu)\b",
    re.IGNORECASE
)


def extract_strength(product_name: str) -> str | None:
    match = STRENGTH_PATTERN.search(product_name)

    if not match:
        return None

    return re.sub(r"\s+", " ", match.group()).strip()


def build_clarification_response(
    medicine_name: str,
    candidates: list
) -> str:

    if not candidates:
        return (
            f"I couldn't find a matching product for "
            f"{medicine_name}."
        )

    products = []

    for candidate in candidates:

        if hasattr(candidate, "model_dump"):
            candidate = candidate.model_dump()

        products.append(candidate)

    strengths = {}

    for product in products:

        strength = extract_strength(
            product["product_name"]
        )

        if strength:
            strengths.setdefault(
                strength,
                []
            ).append(product)

    if len(strengths) > 1:

        options = "\n".join(
            f"{index}. {strength}"
            for index, strength in enumerate(
                sorted(strengths),
                start=1
            )
        )

        return (
            f"I found multiple strengths for "
            f"{medicine_name}:\n\n"
            f"{options}\n\n"
            f"Which strength would you like?"
        )

    if len(products) > 1:

        options = "\n".join(
            f"{index}. {product['product_name']}"
            for index, product in enumerate(
                products,
                start=1
            )
        )

        return (
            f"I found multiple products for "
            f"{medicine_name}:\n\n"
            f"{options}\n\n"
            f"Which product would you prefer?"
        )

    return (
        f"I found {products[0]['product_name']}. "
        f"Would you like to select this product?"
    )