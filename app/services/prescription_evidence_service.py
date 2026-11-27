from typing import Any

from app.services.vector_store_service import (
    search_regulatory_evidence
)


def research_prescription_evidence(
    product_name: str,
    active_ingredient: str | None = None,
    jurisdiction: str = "IN",
    top_k: int = 8
) -> dict[str, Any]:
    """
    Retrieve candidate regulatory evidence for a medicine.

    Retrieval does not establish prescription status.
    """

    if not product_name.strip():
        raise ValueError("Product name cannot be empty.")

    query_parts = [
        product_name,
        active_ingredient or "",
        "prescription requirements",
        "Schedule H Schedule H1 Schedule X",
        "drug classification"
    ]

    query = " ".join(
        part for part in query_parts if part
    )

    evidence = search_regulatory_evidence(
        query=query,
        jurisdiction=jurisdiction,
        top_k=top_k
    )

    return {
        "product_name": product_name,
        "active_ingredient": active_ingredient,
        "jurisdiction": jurisdiction.upper(),
        "evidence_status": (
            "CANDIDATE_EVIDENCE_FOUND"
            if evidence
            else "NO_CANDIDATE_EVIDENCE"
        ),
        "evidence_count": len(evidence),
        "evidence": evidence,
        "requires_human_review": True,
        "message": (
            "Candidate regulatory evidence retrieved. "
            "Product-specific prescription classification "
            "has not been verified."
        )
    }