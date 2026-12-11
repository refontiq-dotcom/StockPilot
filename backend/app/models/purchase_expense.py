"""Dépenses libres liées à un achat (spec §6, §11, §12).

Aucune liste de catégories imposée : le libellé est libre. Une dépense peut
être « incorporable » (elle rentre dans le coût d'acquisition réel) ou non
(reste visible, sans toucher au CMP). La répartition est sélective :
valeur / quantité / poids / volume / affectation directe.
"""

from datetime import datetime
from enum import StrEnum
from typing import Optional

from pydantic import BaseModel, Field


class AllocationMethod(StrEnum):
    VALUE = "value"
    QUANTITY = "quantity"
    WEIGHT = "weight"
    VOLUME = "volume"
    DIRECT = "direct"


class PurchaseExpense(BaseModel):
    model_config = {"extra": "ignore"}

    id: str
    account_id: str
    purchase_id: str
    label: str
    category: Optional[str] = None  # libellé libre, non imposé
    amount: float = Field(ge=0, multiple_of=0.01)  # devise du dossier
    currency: str
    rate_to_xof: Optional[float] = Field(default=None, gt=0)
    amount_xof: float = Field(default=0.0, ge=0)
    allocable: bool = True  # False = visible mais hors CMP
    allocation_method: Optional[AllocationMethod] = None
    product_id: Optional[str] = None  # requis si allocation_method == DIRECT
    notes: Optional[str] = None
    created_at: datetime

    @classmethod
    def from_doc(cls, doc: dict) -> "PurchaseExpense":
        data = {k: v for k, v in doc.items() if k != "_id"}
        if "_id" in doc:
            data["id"] = str(doc["_id"])
        return cls(**data)


class PurchaseExpenseCreate(BaseModel):
    label: str = Field(min_length=1, max_length=120, strip_whitespace=True)
    category: Optional[str] = Field(default=None, max_length=80)
    amount: float = Field(ge=0, multiple_of=0.01)
    currency: str = Field(min_length=3, max_length=3)
    rate_to_xof: Optional[float] = Field(default=None, gt=0)
    allocable: bool = True
    allocation_method: Optional[AllocationMethod] = None
    product_id: Optional[str] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class PurchaseExpenseUpdate(BaseModel):
    label: Optional[str] = Field(default=None, min_length=1, max_length=120, strip_whitespace=True)
    category: Optional[str] = Field(default=None, max_length=80)
    amount: Optional[float] = Field(default=None, ge=0, multiple_of=0.01)
    allocable: Optional[bool] = None
    allocation_method: Optional[AllocationMethod] = None
    product_id: Optional[str] = None
    notes: Optional[str] = Field(default=None, max_length=1000)
