"""Réceptions (spec §10, §11, §12).

Une réception est indépendante de l'ordre ET du paiement : un achat peut être
réceptionné sans être payé. Chaque réception validée crée des mouvements de
stock ENTRANTS via le mécanisme existant, met à jour les quantités, calcule le
coût d'acquisition réel et réactualise le CMP du produit (dans la même
transaction).

- `missing` / `damaged` sont déclarés par ligne : les unités endommagées
  n'entrent pas en stock vendable (elles restent tracées), leur coût est
  absorbé par les unités saines.
- Le coût unitaire de réception est figé (`unit_cost_xof`) pour alimenter le
  CMP ; les régularisations postérieures (frais provisoires → réels) passent
  par `cost_history`, sans seconde entrée de stock.
"""

from datetime import datetime
from enum import StrEnum
from typing import List, Optional

from pydantic import BaseModel, Field


class ReceptionStatus(StrEnum):
    PENDING = "pending"
    VALIDATED = "validated"
    CANCELLED = "cancelled"


class ReceptionLineStatus(StrEnum):
    OPEN = "open"
    FULL = "full"
    PARTIAL = "partial"
    SHORT = "short"  # manquant déclaré


class ReceptionLine(BaseModel):
    model_config = {"extra": "ignore"}

    line_index: int  # position de la ligne dans l'achat (stable)
    product_id: str
    ordered_quantity: int
    received_quantity: int = 0  # unités valides entrées en stock
    missing_quantity: int = 0
    damaged_quantity: int = 0
    # Coût unitaire de réception (valeur FCFA) figé à la validation :
    # (valeur ligne + part des dépenses incorporables) / unités saines.
    unit_cost_xof: float = 0.0
    status: ReceptionLineStatus = ReceptionLineStatus.OPEN
    notes: Optional[str] = None

    @classmethod
    def from_doc(cls, doc: dict) -> "ReceptionLine":
        return cls(**{k: v for k, v in doc.items() if k != "_id"})


class Reception(BaseModel):
    model_config = {"extra": "ignore"}

    id: str
    account_id: str
    purchase_id: str
    user_id: str
    received_at: datetime
    status: ReceptionStatus = ReceptionStatus.PENDING
    lines: List[ReceptionLine] = []
    notes: Optional[str] = None
    validated_at: Optional[datetime] = None

    @classmethod
    def from_doc(cls, doc: dict) -> "Reception":
        data = {k: v for k, v in doc.items() if k != "_id"}
        return cls(**data)


class ReceptionLineCreate(BaseModel):
    line_index: int = Field(ge=0)
    received_quantity: int = Field(ge=0)
    missing_quantity: int = Field(default=0, ge=0)
    damaged_quantity: int = Field(default=0, ge=0)
    notes: Optional[str] = Field(default=None, max_length=500)


class ReceptionCreate(BaseModel):
    received_at: Optional[datetime] = None
    lines: List[ReceptionLineCreate] = Field(min_length=1)
    notes: Optional[str] = Field(default=None, max_length=2000)
    validate_now: bool = False  # True = valider immédiatement (mouvements + CMP)


class CostHistoryEntry(BaseModel):
    """Entrée immuable du historique de coût d'acquisition (spec §12)."""

    model_config = {"extra": "ignore"}

    id: str
    account_id: str
    product_id: str
    purchase_id: Optional[str]
    reception_id: Optional[str]
    kind: str  # "reception" | "regularization"
    quantity: int
    unit_cost_xof: float
    cmp_before_xof: float
    cmp_after_xof: float
    notes: Optional[str] = None
    created_at: datetime
    created_by: str

    @classmethod
    def from_doc(cls, doc: dict) -> "CostHistoryEntry":
        data = {k: v for k, v in doc.items() if k != "_id"}
        return cls(**data)


class ReceptionRegularization(BaseModel):
    """Régularisation post-validation (spec §12) : passage d'un coût provisoire au réel.

    Aucune seconde entrée de stock : seule la valeur du stock (CMP) est ajustée
    par `adjustment_xof` (signé : réel − provisoire), tracée dans `cost_history`.
    """

    model_config = {"extra": "ignore"}

    product_id: str
    adjustment_xof: float = 0.0  # signé ; 0 = simple traçabilité (notes)
    notes: Optional[str] = Field(default=None, max_length=1000)
