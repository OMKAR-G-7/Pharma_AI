from app.services.prescription_evidence_service import (
    research_prescription_evidence
)


result = research_prescription_evidence(
    product_name="Mucosolvan",
    active_ingredient="Ambroxol",
    jurisdiction="IN"
)

print("\nPRESCRIPTION EVIDENCE RESEARCH")
print("Product:", result["product_name"])
print("Ingredient:", result["active_ingredient"])
print("Jurisdiction:", result["jurisdiction"])
print("Status:", result["evidence_status"])
print("Evidence count:", result["evidence_count"])

for index, item in enumerate(result["evidence"], start=1):
    print(f"\nEvidence {index}")
    print("Source:", item["source_name"])
    print("Page:", item["page_number"])
    print("Distance:", round(item["distance"], 3))
    print("Content:", item["content"][:400])

print("\nHuman review required:", result["requires_human_review"])