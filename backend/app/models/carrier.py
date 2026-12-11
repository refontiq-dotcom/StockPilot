"""Transporteurs / transitaires (spec §4).

Entité indépendante du fournisseur : un transitaire peut facturer un achat
sans être le fournisseur des marchandises. Les paiements au transitaire sont
suivis séparément de ceux du fournisseur (spec §9).
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class Carrier(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    account_id: str
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None
    active: bool = True
    created_at: datetime
    updated_at: Optional[datetime] = None


class CarrierCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120, strip_whitespace=True)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[str] = Field(default=None, max_length=200)
    address: Optional[str] = Field(default=None, max_length=400)
    notes: Optional[str] = Field(default=None, max_length=2000)


class CarrierUpdate(CarrierCreate):
    active: bool = True


class CarrierPublic(Carrier):
    total_billed_xof: float = 0.0  # valeur XOF des frais facturés (transports + transit)
    total_paid_xof: float = 0.0
    due_xof: float = 0.0

    @classmethod
    def from_carrier(cls, c: dict) -> "CarrierPublic":
        data = {k: v for k, v in c.items() if k != "_id"}
        # Le repo renvoie '_id' comme string → on le mappe vers 'id'
        if "_id" in c:
            data["id"] = c["_id"]
        data.setdefault("total_billed_xof", 0.0)
        data.setdefault("total_paid_xof", 0.0)
        data.setdefault("due_xof", 0.0)
        return cls(**data)


class CarrierWithStats(CarrierPublic):
    purchase_count: int = 0
