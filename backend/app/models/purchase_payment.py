"""Paiements (spec §9). Append-only : aucun paiement ne crée de mouvement de stock.

On distingue explicitement les paiements au fournisseur de ceux au transitaire :
`payee_kind` porte « supplier » ou « carrier ». Le solde (non payé / partiel /
payé) est calculé sur les montants XOF ; un paiement dépassant le dû est
rejeté (409 `PAYMENT_EXCEEDS_DUE`), sauf crédit explicite documenté (hors périmètre v1).
"""

from datetime import datetime
from enum import StrEnum
from typing import Optional

from pydantic import BaseModel, Field

from app.models.money import VALUATION_CURRENCY


class PayeeKind(StrEnum):
    SUPPLIER = "supplier"
    CARRIER = "carrier"


class PaymentMethod(StrEnum):
    CASH = "cash"
    TRANSFER = "transfer"
    CHECK = "check"
    OTHER = "other"


class PurchasePayment(BaseModel):
    model_config = {"extra": "ignore"}

    id: str
    account_id: str
    purchase_id: str
    payee_kind: PayeeKind
    payee_id: str  # fournisseur OU transitaire (selon payee_kind)
    amount: float = Field(ge=0.01, multiple_of=0.01)  # devise du dossier
    currency: str = VALUATION_CURRENCY
    rate_to_xof: Optional[float] = Field(default=None, gt=0)
    amount_xof: float = Field(default=0.0, ge=0)
    method: PaymentMethod = PaymentMethod.CASH
    paid_at: datetime
    notes: Optional[str] = None
    created_at: datetime
    created_by: str  # user_id

    @classmethod
    def from_doc(cls, doc: dict) -> "PurchasePayment":
        data = {k: v for k, v in doc.items() if k != "_id"}
        if "_id" in doc:
            data["id"] = str(doc["_id"])
        return cls(**data)


class PurchasePaymentCreate(BaseModel):
    payee_kind: PayeeKind
    payee_id: str
    amount: float = Field(ge=0.01, multiple_of=0.01)
    currency: str = Field(default=VALUATION_CURRENCY, min_length=3, max_length=3)
    rate_to_xof: Optional[float] = Field(default=None, gt=0)
    method: PaymentMethod = PaymentMethod.CASH
    paid_at: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=1000)
