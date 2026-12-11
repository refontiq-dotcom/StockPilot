"""Clients du vendeur : suivi des coordonnées, historique d'achats et fidélité."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class Customer(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    account_id: str
    name: str
    phone: str
    notes: Optional[str] = None
    sales_count: int = 0
    total_spent_xof: float = 0.0
    last_sale_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=3, max_length=40)
    notes: Optional[str] = Field(default=None, max_length=1000)


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, min_length=3, max_length=40)
    notes: Optional[str] = Field(default=None, max_length=1000)
