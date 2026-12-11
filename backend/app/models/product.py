from datetime import datetime
from enum import StrEnum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ProductStatus(StrEnum):
    OK = "ok"
    LOW = "low"
    OUT = "out"


class Product(BaseModel):
    """Document produit (représente le document Mongo)."""

    model_config = ConfigDict(extra="ignore")

    id: str
    account_id: str
    category_id: Optional[str] = None
    name: str
    sku: str
    description: Optional[str] = None
    purchase_price: float
    selling_price: float
    quantity: int
    minimum_quantity: int
    active: bool = True
    # --- Coût d'acquisition (module Achats, spec §11-§12) — additif, par défaut ---
    # CMP : coût moyen pondéré courant (valeur de référence FCFA). Distinct de
    # `purchase_price` (= dernier prix fournisseur). `total_cost` = valeur du
    # stock vendable au CMP. Champs physiques pour les méthodes d'allocation.
    avg_cost: float = 0.0
    total_cost: float = 0.0
    weight_kg: Optional[float] = None
    volume_m3: Optional[float] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    @property
    def status(self) -> ProductStatus:
        if self.quantity == 0:
            return ProductStatus.OUT
        if self.quantity <= self.minimum_quantity:
            return ProductStatus.LOW
        return ProductStatus.OK


class ProductPublic(Product):
    """Version renvoyée par l'API : le statut est calculé, jamais stocké."""

    status: ProductStatus = ProductStatus.OK

    @classmethod
    def from_product(cls, p: Product) -> "ProductPublic":
        data = p.model_dump()
        data["status"] = p.status
        return cls(**data)


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120, strip_whitespace=True)
    sku: str = Field(min_length=1, max_length=64, strip_whitespace=True)
    description: Optional[str] = Field(default=None, max_length=2000)
    category_id: Optional[str] = None
    purchase_price: float = Field(ge=0, multiple_of=0.01)
    selling_price: float = Field(ge=0, multiple_of=0.01)
    quantity: int = Field(default=0, ge=0)
    minimum_quantity: int = Field(default=0, ge=0)
    # Caractéristiques physiques (optionnelles) : alimentent les méthodes
    # d'allocation par poids / volume (spec §6, §11).
    weight_kg: Optional[float] = Field(default=None, ge=0)
    volume_m3: Optional[float] = Field(default=None, ge=0)


class ProductUpdate(BaseModel):
    """`quantity` n'existe volontairement PAS ici : le stock ne bouge que par mouvements."""

    name: str = Field(min_length=1, max_length=120, strip_whitespace=True)
    description: Optional[str] = Field(default=None, max_length=2000)
    category_id: Optional[str] = None
    purchase_price: float = Field(ge=0, multiple_of=0.01)
    selling_price: float = Field(ge=0, multiple_of=0.01)
    minimum_quantity: int = Field(ge=0)
    weight_kg: Optional[float] = Field(default=None, ge=0)
    volume_m3: Optional[float] = Field(default=None, ge=0)
