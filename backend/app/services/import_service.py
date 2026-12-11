"""Service suivi logistique des imports (spec §13).

Règles métier :
1. Une fiche logistique par import : transitaire sélectionné depuis sa fiche,
   dossier d'achat rattachable (optionnel), statut initial `ordered`.
2. Chaîne de statuts simple : ordered → preparing → in_transit → in_customs →
   arrived → received. Toute transition en AVANT est journalisée dans
   `status_history` ; le retour en arrière est refusé (409).
3. Les transitions sont atomiques (conditionnées sur le statut courant) pour
   ne pas perdre une écriture en concurrence.
4. Isolation inter-comptes (bornée dans le repository).
"""

from typing import List, Optional

from app.core.errors import conflict, not_found
from app.models.import_tracking import (
    ImportShipment,
    ImportShipmentCreate,
    ImportShipmentUpdate,
    ImportStatus,
    ImportStatusAdvance,
)
from app.repositories import (
    CarrierRepository,
    Database,
    ImportShipmentRepository,
    PurchaseRepository,
)

# Ordre de la chaîne de statuts (spec §13).
_STATUS_CHAIN: List[ImportStatus] = [
    ImportStatus.ORDERED,
    ImportStatus.PREPARING,
    ImportStatus.IN_TRANSIT,
    ImportStatus.IN_CUSTOMS,
    ImportStatus.ARRIVED,
    ImportStatus.RECEIVED,
]


class ImportService:
    def __init__(self, db: Database):
        self.db = db
        self.shipments = ImportShipmentRepository(db)
        self.carriers = CarrierRepository(db)
        self.purchases = PurchaseRepository(db)

    # --- Création ------------------------------------------------------------
    async def create(self, account_id: str, data: ImportShipmentCreate) -> dict:
        if data.carrier_id:
            if await self.carriers.get(data.carrier_id, account_id, active_only=False) is None:
                raise not_found("Transitaire introuvable.")
        if data.purchase_id:
            if await self.purchases.get(data.purchase_id, account_id) is None:
                raise not_found("Dossier d'achat introuvable.")

        doc = {
            "account_id": account_id,
            "purchase_id": self.db.oid(data.purchase_id) if data.purchase_id else None,
            "carrier_id": self.db.oid(data.carrier_id) if data.carrier_id else None,
            "origin_country": data.origin_country,
            "transport_mode": data.transport_mode,
            "shipment_ref": data.shipment_ref,
            "status": ImportStatus.ORDERED.value,
            "status_history": [
                {"status": ImportStatus.ORDERED.value, "at": self.db.now(), "note": None}
            ],
            "documents": [],
            "expected_departure": data.expected_departure,
            "expected_arrival": data.expected_arrival,
            "notes": data.notes,
            "created_at": self.db.now(),
        }
        await self.shipments.create(doc)
        return await self.get(account_id, doc["_id"])

    # --- Lecture ---------------------------------------------------------------
    async def get(self, account_id: str, shipment_id: str) -> dict:
        doc = await self.shipments.get(shipment_id, account_id)
        if doc is None:
            raise not_found("Fiche d'import introuvable.")
        return self._public(doc)

    async def list(
        self,
        account_id: str,
        *,
        purchase_id: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[List[dict], int]:
        docs, total = await self.shipments.list(
            account_id, purchase_id=purchase_id, status=status, page=page, page_size=page_size
        )
        return [self._public(d) for d in docs], total

    # --- Modification descriptive (+ changement de statut éventuel) ----------
    async def update(
        self,
        account_id: str,
        shipment_id: str,
        data: ImportShipmentUpdate,
    ) -> dict:
        doc = await self.get(account_id, shipment_id)

        set_doc = await self._descriptive_set(account_id, data)
        if set_doc:
            updated = await self.shipments.update(shipment_id, account_id, set_doc)
            if updated is None:
                raise not_found("Fiche d'import introuvable.")

        if data.status is not None:
            await self.advance(account_id, shipment_id, data.status)
            return await self.get(account_id, shipment_id)
        if set_doc:
            return await self.get(account_id, shipment_id)
        return doc

    async def _descriptive_set(self, account_id: str, data: ImportShipmentUpdate) -> dict:
        set_doc: dict = {}
        if data.purchase_id:
            # Rattachement au dossier d'achat : le dossier doit exister.
            if await self.purchases.get(data.purchase_id, account_id) is None:
                raise not_found("Dossier d'achat introuvable.")
            set_doc["purchase_id"] = self.db.oid(data.purchase_id)
        if data.carrier_id:
            if await self.carriers.get(data.carrier_id, account_id, active_only=False) is None:
                raise not_found("Transitaire introuvable.")
            set_doc["carrier_id"] = self.db.oid(data.carrier_id)
        if data.origin_country:
            set_doc["origin_country"] = data.origin_country
        if data.transport_mode is not None:
            set_doc["transport_mode"] = data.transport_mode
        if data.shipment_ref is not None:
            set_doc["shipment_ref"] = data.shipment_ref
        if data.expected_departure is not None:
            set_doc["expected_departure"] = data.expected_departure
        if data.expected_arrival is not None:
            set_doc["expected_arrival"] = data.expected_arrival
        if data.notes is not None:
            set_doc["notes"] = data.notes
        return set_doc

    # --- Avancement de statut (chaîne en avant uniquement) -----------------------
    async def advance(
        self,
        account_id: str,
        shipment_id: str,
        status: ImportStatus,
        note: Optional[str] = None,
    ) -> dict:
        """Fait avancer la fiche dans la chaîne de statuts (jamais en arrière).

        La transition est conditionnée sur le statut lu : si un autre appel a
        changé la fiche entre-temps, on répond 409 plutôt que d'écraser.
        """
        doc = await self.get(account_id, shipment_id)
        current = ImportStatus(doc["status"])
        target = status

        if target == current:
            raise conflict(
                "Cette fiche est déjà dans ce statut.",
                code="IMPORT_STATUS_UNCHANGED",
            )
        if _STATUS_CHAIN.index(target) < _STATUS_CHAIN.index(current):
            raise conflict(
                "Retour en arrière impossible : le suivi d'import n'avance qu'en avant.",
                code="IMPORT_STATUS_BACKWARD",
            )

        result = await self.shipments.coll.update_one(
            {"_id": self.db.oid(shipment_id), "account_id": account_id, "status": current.value},
            {
                "$set": {"status": target.value, "updated_at": self.db.now()},
                "$push": {"status_history": {"status": target.value, "at": self.db.now(), "note": note}},
            },
        )
        if result.matched_count == 0:
            raise conflict(
                "Le statut de cette fiche a changé : rechargez-la avant de continuer.",
                code="IMPORT_STATUS_CONFLICT",
            )
        return await self.get(account_id, shipment_id)

    async def advance_with_model(
        self,
        account_id: str,
        shipment_id: str,
        data: ImportStatusAdvance,
    ) -> dict:
        return await self.advance(account_id, shipment_id, data.status, data.note)

    # --- Sérialisation -----------------------------------------------------------
    @staticmethod
    def _public(doc: dict) -> dict:
        data = {k: v for k, v in doc.items() if k != "_id"}
        data["id"] = doc["_id"]
        shipment = ImportShipment.from_doc(data)
        out = shipment.model_dump(mode="json")
        out["id"] = data["id"]
        return out
