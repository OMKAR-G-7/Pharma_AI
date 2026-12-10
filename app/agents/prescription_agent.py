from datetime import datetime, timezone

from langchain_ollama import ChatOllama

from app.schemas.prescription import (
    PrescriptionRequest,
    PrescriptionAssessment,
    PrescriptionEvidence
)

from app.services.prescription_evidence_service import (
    research_prescription_evidence
)


# Local LLM configuration
llm = ChatOllama(
    model="llama3.2",
    temperature=0,
    num_ctx=4096,
    num_thread=4,
    keep_alive="5m"
)

structured_llm = llm.with_structured_output(
    PrescriptionAssessment
)


def assess_prescription(
    request: PrescriptionRequest
) -> PrescriptionAssessment:

    # 1. Retrieve candidate regulatory evidence
    research = research_prescription_evidence(
        product_name=request.product_name,
        active_ingredient=request.active_ingredient,
        jurisdiction=request.jurisdiction,
        top_k=8
    )

    # 2. Convert retrieved evidence into validated schema objects
    evidence_items = []

    retrieved_at = datetime.now(
        timezone.utc
    ).isoformat()

    for item in research["evidence"]:

        evidence_items.append(
            PrescriptionEvidence(
                source_name=item["source_name"],
                source_url=item["source_url"],
                evidence_text=item["content"],
                retrieved_at=retrieved_at,
                page_number=item["page_number"]
            )
        )

    # 3. No evidence: fail safely without unnecessary LLM call
    if not evidence_items:

        return PrescriptionAssessment(
            product_id=request.product_id,
            product_name=request.product_name,
            active_ingredient=request.active_ingredient,
            jurisdiction=request.jurisdiction,
            prescription_required="UNKNOWN",
            verification_status="UNVERIFIED",
            evidence=[],
            reasoning=(
                "No candidate regulatory evidence was retrieved. "
                "Prescription status cannot be established."
            ),
            requires_human_review=True
        )

    # 4. Prepare evidence for LLM interpretation
    evidence_context = "\n\n".join(
        [
            (
                f"Source: {item.source_name}\n"
                f"URL: {item.source_url}\n"
                f"Evidence: {item.evidence_text[:1500]}"
            )
            for item in evidence_items
        ]
    )

    prompt = f"""
You are a pharmaceutical regulatory evidence analysis assistant.

PRODUCT INFORMATION:

Product ID: {request.product_id}
Product Name: {request.product_name}
Active Ingredient: {request.active_ingredient}
Jurisdiction: {request.jurisdiction}

RETRIEVED REGULATORY EVIDENCE:

{evidence_context}

YOUR TASK:

1. Analyze the retrieved evidence.
2. Explain what the evidence actually establishes.
3. Identify missing product-specific information.
4. Identify whether the evidence directly identifies the medicine
   or only describes general regulatory requirements.
5. Do not invent ingredients, strengths, formulations, schedules,
   regulatory provisions, or source references.
6. Do not assume that a general Schedule H, H1 or X provision
   establishes the classification of this particular product.
7. Do not independently declare the medicine prescription-free.
8. If product-specific verification is incomplete, explain why.

MANDATORY OUTPUT RESTRICTIONS:

prescription_required MUST be UNKNOWN.
verification_status MUST be UNVERIFIED.
requires_human_review MUST be True.

Return a structured PrescriptionAssessment.
"""

    # 5. Ask LLM to interpret the retrieved evidence
    result = structured_llm.invoke(prompt)

    # 6. Enforce conservative classification
    # LLM interpretation cannot independently verify legal status.
    reasoning = result.reasoning.strip()

    if not reasoning:
        reasoning = (
            "The retrieved regulatory passages describe general "
            "prescription and labelling requirements. They do not "
            "establish the product-specific regulatory classification "
            "of this medicine in the requested jurisdiction. "
            "Therefore, prescription status remains UNKNOWN."
        )

    return result.model_copy(
        update={
            "product_id": request.product_id,
            "product_name": request.product_name,
            "active_ingredient": request.active_ingredient,
            "jurisdiction": request.jurisdiction,
            "prescription_required": "UNKNOWN",
            "verification_status": "UNVERIFIED",
            "evidence": evidence_items,
            "reasoning": reasoning,
            "requires_human_review": True
        }
    )