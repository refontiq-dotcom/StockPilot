from datetime import datetime
from enum import StrEnum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class MovementType(StrEnum):
    IN = "in"
    OUT = "out"


class Movement(BaseModel):
    """Document mouvement de stock – immuable."""

    model_config = ConfigDict(extra="ignore")

    id: str
    account_id: str
    product_id: str
    user_id: str
    movement_type: MovementType
    quantity: int
    previous_quantity: int
    new_quantity: int
    reason: Optional[str] = None
    created_at: datetime


class MovementCreate(BaseModel):
    product_id: str
    movement_type: MovementType
    quantity: int = Field(ge=1)
    # Obligatoire pour une sortie, facultative pour une entrée
    reason: Optional[str] = Field(default=None, max_length=500)
