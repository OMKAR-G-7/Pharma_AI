from typing import Optional
from pydantic import BaseModel, Field

class MedicineItem(BaseModel):

    medicine: str = Field(description="Medicine name mentioned by the user")

    dosage: Optional[str] = Field(default=None,description="Dosage if explicitly mentioned, e.g. 500 mg or 650 mg")

    quantity: Optional[int] = Field(default=None,description="Number of units requested. Convert words like two to 2.")

    unit: Optional[str] = Field(default=None,description="Unit if mentioned, such as tablet, strip, bottle, capsule")

class OrderExtraction(BaseModel):

    items: list[MedicineItem] = Field(default_factory=list,description="All medicines mentioned in the user's request")

    needs_clarification: bool = Field(default=False,description="Whether clarification is required to identify the medicine request")

    clarification_question: Optional[str] = Field(default=None,description="Question to ask the customer if clarification is needed")