"""Achats (spec §5, §7, §8).

Un achat = un bon de commande multi-produits. La création d'un achat
n'augmente PAS le stock : c'est la réception (spec §10) qui le fait, via le
mécanisme de mouvements existant.

Multi-devises : le montant d'origine est conservé avec sa devise et son taux ;
`*_xof` porte la valeur de référence (FCFA) figée à l'écriture.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import List, Optional

from pydantic import BaseModel, Field

from app.models.money import Money, VALUATION_CURRENCY
from app.models.purchase_expense import PurchaseExpenseCreate


class PurchaseType(StrEnum):
    LOCAL = "local"
    INTERNATIONAL = "international"


class PurchaseStatus(StrEnum):
    DRAFT = "draft"
    ORDERED = "ordered"
    PARTIALLY_RECEIVED = "partially_received"
    RECEIVED = "received"  # entièrement réceptionné
    CANCELLED = "cancelled"


class PaymentStatus(StrEnum):
    UNPAID = "unpaid"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"


class PurchaseLine(BaseModel):
    """Ligne de commande. `total` est le montant d'origine, `total_xof` la valeur FCFA."""

    product_id: str
    quantity: int = Field(ge=1)
    unit_price: float = Field(ge=0, multiple_of=0.01)  # devise du dossier
    discount: float = Field(default=0.0, ge=0, multiple_of=0.01)  # total sur la ligne, devise du dossier
    total: float = Field(ge=0, multiple_of=0.01)  # (qty × prix − remise)
    total_xof: float = Field(default=0.0, ge=0, description="Équivalent FCFA figé")


class PurchaseLineCreate(BaseModel):
    product_id: str
    quantity: int = Field(ge=1)
    unit_price: float = Field(ge=0, multiple_of=0.01)
    discount: float = Field(default=0.0, ge=0, multiple_of=0.01)
    # total / total_xof sont calculés par le service, jamais transmis depuis le client.


class Purchase(BaseModel):
    model_config = {"extra": "ignore"}

    id: str
    account_id: str
    user_id: str
    reference: str  # auto (ex. ACH-2026-0001)
    type: PurchaseType
    supplier_id: str
    # Transit / transport (spec §7, §13) : optionnel pour un achat local.
    carrier_id: Optional[str] = None
    order_date: datetime
    expected_date: Optional[datetime] = None  # réception attendue
    currency: str = VALUATION_CURRENCY
    rate_to_xof: Optional[float] = Field(default=None, gt=0)
    invoice_ref: Optional[str] = None
    notes: Optional[str] = None
    lines: List[PurchaseLine] = []
    # Totaux figés (valeur d'origine + FCFA)
    total: float = 0.0
    total_xof: float = 0.0
    status: PurchaseStatus = PurchaseStatus.DRAFT

    # Calculés, jamais stockés (remplis par le service) :
    expenses_total_xof: float = 0.0   # dépenses incorporables au coût
    paid_xof: float = 0.0
    due_xof: float = 0.0

    @classmethod
    def from_doc(cls, doc: dict) -> "Purchase":
        data = {k: v for k, v in doc.items() if k != "_id"}
        return cls(**data)


class PurchaseCreate(BaseModel):
    type: PurchaseType
    supplier_id: str
    carrier_id: Optional[str] = None
    order_date: datetime
    expected_date: Optional[datetime] = None
    currency: str = Field(default=VALUATION_CURRENCY, min_length=3, max_length=3)
    rate_to_xof: Optional[float] = Field(default=None, gt=0)
    invoice_ref: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=2000)
    lines: List[PurchaseLineCreate] = Field(min_length=1)
    # Dépenses libres ajoutées au moment de la création (spec §6) ; optionnel.
    expenses: Optional[List["PurchaseExpenseCreate"]] = None


class PurchaseUpdate(BaseModel):
    """Modification limitée : le dossier ne devient pas un panier modifiable.

    On ne modifie que des champs descriptifs tant que le dossier n'est pas
    annulé ; les lignes sont figées à la validation (statut `ordered`).
    """

    type: Optional[PurchaseType] = None
    order_date: Optional[datetime] = None
    expected_date: Optional[datetime] = None
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    rate_to_xof: Optional[float] = Field(default=None, gt=0)
    invoice_ref: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=2000)


class PurchasePublic(Purchase):
    """Version API : ajoute les champs calculés (dépenses, paiements, solde)."""

    expenses_total_xof: float = 0.0
    paid_xof: float = 0.0
    due_xof: float = 0.0

    @classmethod
    def from_purchase(cls, p: "Purchase") -> "PurchasePublic":
        data = p.model_dump()
        return cls(**data)


class PurchaseWithStats(PurchasePublic):
    """Version enrichie pour le détail : nb réceptions, dépenses, paiements."""

    receptions_count: int = 0
    expenses_count: int = 0
    payments_count: int = 0
