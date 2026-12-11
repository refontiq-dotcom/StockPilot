"""Suivi logistique des imports (spec §13).

Une fiche logistique par import, avec une chaîne de statuts simple adaptée à
une PME : commandé → en préparation → en transit → en douane → arrivé →
réceptionné. Le transitaire est sélectionné depuis sa fiche ; le dossier d'achat
peut lui être rattaché.
"""

from datetime import datetime
from enum import StrEnum
from typing import List, Optional

from pydantic import BaseModel, Field


class ImportStatus(StrEnum):
    ORDERED = "ordered"              # commande passée au fournisseur
    PREPARING = "preparing"          # préparation / regroupement
    IN_TRANSIT = "in_transit"        # en route (transport)
    IN_CUSTOMS = "in_customs"        # en douane
    ARRIVED = "arrived"             # arrivé au port / destination
    RECEIVED = "received"          # réceptionné et vérifié


class ImportShipment(BaseModel):
    model_config = {"extra": "ignore"}

    id: str
    account_id: str
    purchase_id: Optional[str]  # rattachement à un achat (optionnel)
    carrier_id: Optional[str]
    origin_country: str
    transport_mode: Optional[str] = None  # maritime / aérien / routier / combiné
    shipment_ref: Optional[str] = None     # n° de conteneur / BL / lettre de transport
    status: ImportStatus = ImportStatus.ORDERED
    status_history: List[dict] = []        # [{status, at, note}]
    documents: List[dict] = []            # [{label, url_or_note}]
    expected_departure: Optional[datetime] = None
    expected_arrival: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    @classmethod
    def from_doc(cls, doc: dict) -> "ImportShipment":
        data = {k: v for k, v in doc.items() if k != "_id"}
        return cls(**data)


class ImportShipmentCreate(BaseModel):
    purchase_id: Optional[str] = None
    carrier_id: Optional[str] = None
    origin_country: str = Field(min_length=2, max_length=80)
    transport_mode: Optional[str] = Field(default=None, max_length=40)
    shipment_ref: Optional[str] = Field(default=None, max_length=80)
    expected_departure: Optional[datetime] = None
    expected_arrival: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=2000)


class ImportShipmentUpdate(ImportShipmentCreate):
    status: Optional[ImportStatus] = None


class ImportStatusAdvance(BaseModel):
    status: ImportStatus
    note: Optional[str] = Field(default=None, max_length=500)
