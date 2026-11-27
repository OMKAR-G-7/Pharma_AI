from typing import Optional, Literal
from pydantic import BaseModel, Field


class UserIntent(BaseModel):

    intent: Literal[
        "ORDER",
        "MEDICINE_ADVICE",
        "REFILL",
        "ORDER_STATUS",
        "GENERAL",
        "UNKNOWN"
    ]

    medicine: Optional[str] = None

    quantity: Optional[int] = None

    symptoms: list[str] = Field(
        default_factory=list
    )

    suggested_medicines: list[str] = Field(
        default_factory=list,
        description=(
            "For MEDICINE_ADVICE, suggest relevant commonly used "
            "medicine names based on the symptoms. "
            "Do not leave this empty when reasonable suggestions "
            "can be made."
        )
    )

    user_message_summary: Optional[str] = None