import re


# Recognized brand search terms.
# Recognition does not establish product equivalence,
# availability or prescription eligibility.

KNOWN_BRANDS = {
    "dolo": "Dolo",
    "dolo650": "Dolo 650",
    "dolo 650": "Dolo 650",
    "dolo 650 mg": "Dolo 650",
    "dolo-650": "Dolo 650",
    "crocin": "Crocin"
}


def recognize_brand(medicine_name: str):

    normalized = re.sub(
        r"\s+",
        " ",
        medicine_name.casefold()
    ).strip()

    return KNOWN_BRANDS.get(normalized)


def build_unavailable_brand_response(
    medicine_name: str
):

    brand = recognize_brand(medicine_name)

    if brand is None:
        return None

    return (
        f"I recognize {brand}, but I couldn't find "
        "a matching product in our catalogue.\n\n"
        "Nothing from this request has been added "
        "to your cart.\n\n"
        "Please provide the generic medicine name "
        "and strength from its packaging or "
        "prescription if you would like me to "
        "search for another product."
    )