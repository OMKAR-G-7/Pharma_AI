from typing import Optional, Literal
from pydantic import BaseModel, Field, HttpUrl


PrescriptionStatus = Literal["TRUE", "FALSE", "UNKNOWN"]

VerificationStatus = Literal[
    "VERIFIED",
    "UNVERIFIED",
    "CONFLICT"
]


class PrescriptionEvidence(BaseModel):
    source_name: str
    source_url: Optional[HttpUrl] = None
    evidence_text: str
    retrieved_at: Optional[str] = None
    page_number: Optional[int] = None


class PrescriptionRequest(BaseModel):
    product_id: int
    product_name: str
    active_ingredient: Optional[str] = None
    jurisdiction: str = "IN"


class PrescriptionAssessment(BaseModel):
    product_id: int
    product_name: str
    active_ingredient: Optional[str] = None

    jurisdiction: str = "IN"

    prescription_required: PrescriptionStatus = "UNKNOWN"

    verification_status: VerificationStatus = "UNVERIFIED"

    evidence: list[PrescriptionEvidence] = Field(
        default_factory=list
    )

    reasoning: str = ""

    requires_human_review: bool = True