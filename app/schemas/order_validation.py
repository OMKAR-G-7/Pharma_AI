from typing import Optional, Literal
from pydantic import BaseModel, Field


class OrderItemValidation(BaseModel):

    product_id: Optional[int] = None
    product_name: Optional[str] = None

    requested_quantity: int = Field(gt=0)
    available_quantity: Optional[int] = None

    inventory_status: Literal[
        "AVAILABLE",
        "INSUFFICIENT_STOCK",
        "UNKNOWN",
        "NOT_FOUND",
        "AMBIGUOUS"
    ]

    prescription_status: Literal[
        "TRUE",
        "FALSE",
        "UNKNOWN"
    ] = "UNKNOWN"

    safety_decision: Literal[
        "PRESCRIPTION_REQUIRED",
        "CLEARED_FOR_NEXT_CHECK",
        "REVIEW_REQUIRED",
        "NOT_CHECKED"
    ] = "NOT_CHECKED"

    validation_message: str = ""


class OrderValidationResult(BaseModel):

    order_status: Literal[
        "READY",
        "BLOCKED",
        "REVIEW_REQUIRED"
    ]

    items: list[OrderItemValidation] = Field(
        default_factory=list
    )

    total_items: int = 0

    approved_items: int = 0

    blocked_items: int = 0

    review_items: int = 0

    message: str = ""