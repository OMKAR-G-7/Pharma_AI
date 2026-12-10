from app.agents.prescription_agent import assess_prescription

from app.schemas.prescription import PrescriptionRequest


request = PrescriptionRequest(
    product_id=1,
    product_name="Mucosolvan",
    active_ingredient="Ambroxol",
    jurisdiction="IN"
)

print("Running Prescription Intelligence Agent...")

result = assess_prescription(request)

print("\nPRESCRIPTION ASSESSMENT")
print(result.model_dump_json(indent=2))

print("\nVALIDATION")

assert result.prescription_required == "UNKNOWN"
assert result.verification_status == "UNVERIFIED"
assert result.requires_human_review is True

print("All safety assertions passed.")