"""Fournisseurs (spec §3). Entité indépendante du produit et de l'achat.

Un fournisseur peut être lié à de nombreux achats ; son solde (payé / dû)
est calculé à partir des achats et des paiements, jamais stocké.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class Supplier(BaseModel):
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


class SupplierCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120, strip_whitespace=True)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[str] = Field(default=None, max_length=200)
    address: Optional[str] = Field(default=None, max_length=400)
    notes: Optional[str] = Field(default=None, max_length=2000)


class SupplierUpdate(SupplierCreate):
    active: bool = True


class SupplierPublic(Supplier):
    """Version API : ajoute le solde calculé (payé / dû) et le nb d'achats."""

    total_purchased_xof: float = 0.0  # valeur XOF cumulée des achats
    total_paid_xof: float = 0.0
    due_xof: float = 0.0  # total_purchased - total_paid (solde dû au fournisseur)

    @classmethod
    def from_supplier(cls, s: dict) -> "SupplierPublic":
        data = {k: v for k, v in s.items() if k != "_id"}
        # Le repo renvoie '_id' comme string → on le mappe vers 'id'
        if "_id" in s:
            data["id"] = s["_id"]
        data.setdefault("total_purchased_xof", 0.0)
        data.setdefault("total_paid_xof", 0.0)
        data.setdefault("due_xof", 0.0)
        return cls(**data)


class SupplierWithStats(SupplierPublic):
    purchase_count: int = 0
