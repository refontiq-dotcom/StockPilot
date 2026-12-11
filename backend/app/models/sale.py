"""Ventes clients : décrémentation atomique du stock, reçu client et retours."""

from datetime import datetime
from enum import StrEnum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class SaleStatus(StrEnum):
    COMPLETED = "completed"
    RETURNED = "returned"


class SaleLineCreate(BaseModel):
    product_id: str
    quantity: int = Field(ge=1)
    unit_price: Optional[float] = Field(default=None, ge=0)


class SaleLine(BaseModel):
    model_config = ConfigDict(extra="ignore")

    product_id: str
    product_name: str
    sku: str
    quantity: int
    unit_price: float
    total_xof: float


class SaleCreate(BaseModel):
    customer_id: Optional[str] = None
    customer_name: str = Field(min_length=1, max_length=120)
    customer_phone: str = Field(min_length=3, max_length=40)
    notes: Optional[str] = Field(default=None, max_length=1000)
    lines: List[SaleLineCreate] = Field(min_length=1)


class SaleReturnRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class Sale(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    account_id: str
    user_id: str
    reference: str
    customer_id: Optional[str] = None
    customer_name: str
    customer_phone: str
    lines: List[SaleLine] = []
    total_xof: float = 0.0
    status: SaleStatus = SaleStatus.COMPLETED
    notes: Optional[str] = None
    return_reason: Optional[str] = None
    returned_at: Optional[datetime] = None
    created_at: datetime
