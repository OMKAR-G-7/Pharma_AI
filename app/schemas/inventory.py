from typing import Optional, Literal
from pydantic import BaseModel, Field


class InventoryCandidate(BaseModel):
    product_id: int
    product_name: str
    match_method: Literal[
        "EXACT",
        "NORMALIZED",
        "PARTIAL",
        "FUZZY",
        "ALIAS"
    ]


class InventoryResult(BaseModel):

    product_id: Optional[int] = None

    product_name: Optional[str] = None

    requested_quantity: int = Field(gt=0)

    available_quantity: Optional[int] = Field(default=None, ge=0)

    status: Literal[
        "AVAILABLE",
        "INSUFFICIENT_STOCK",
        "UNKNOWN",
        "NOT_FOUND",
        "AMBIGUOUS"
    ]

    message: str

    inventory_source: Literal[
        "UNKNOWN",
        "SIMULATED",
        "REAL"
    ] = "UNKNOWN"

    match_method: Optional[
        Literal["EXACT", "NORMALIZED", "PARTIAL", "FUZZY","ALIAS"]
    ] = None

    candidates: list[InventoryCandidate] = Field(
        default_factory=list
    )


class InventoryBatchResult(BaseModel):

    results: list[InventoryResult] = Field(
        default_factory=list
    )

    total_items: int = 0

    successful_matches: int = 0

    unresolved_items: int = 0