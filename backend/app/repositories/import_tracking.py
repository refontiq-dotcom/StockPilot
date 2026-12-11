"""Suivi d'importation (spec §13) : statut d'expédition, historique, documents.

Chaîne de statut simple pour une PME :
ordered → preparing → in_transit → in_customs → arrived → received.
Le retour en arrière est refusé (cf. service) ; chaque transition est
journalisée dans `status_history`.
"""

from typing import List, Optional

from app.repositories.base import Database


class ImportShipmentRepository:
    def __init__(self, db: Database):
        self.db = db
        self.coll = db.raw["import_shipments"]

    async def create(self, doc: dict) -> dict:
        result = await self.coll.insert_one(doc)
        doc["_id"] = str(result.inserted_id)
        return doc

    async def get(self, shipment_id: str, account_id: str) -> Optional[dict]:
        doc = await self.coll.find_one({"_id": self.db.oid(shipment_id), "account_id": account_id})
        if doc:
            self._stringify(doc)
        return doc

    async def list(
        self,
        account_id: str,
        *,
        purchase_id: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[List[dict], int]:
        query: dict = {"account_id": account_id}
        if purchase_id:
            query["purchase_id"] = self.db.oid(purchase_id)
        if status:
            query["status"] = status
        total = await self.coll.count_documents(query)
        skip = (max(page, 1) - 1) * page_size
        cursor = (
            self.coll.find(query)
            .sort([("created_at", -1), ("_id", -1)])
            .skip(skip)
            .limit(page_size)
        )
        docs = await cursor.to_list(length=page_size)
        for doc in docs:
            self._stringify(doc)
        return docs, total

    async def update(self, shipment_id: str, account_id: str, set_doc: dict) -> Optional[dict]:
        result = await self.coll.update_one(
            {"_id": self.db.oid(shipment_id), "account_id": account_id},
            {"$set": set_doc},
        )
        if result.matched_count == 0:
            return None
        return await self.get(shipment_id, account_id)

    @staticmethod
    def _stringify(doc: dict) -> None:
        doc["_id"] = str(doc["_id"])
        for key in ("purchase_id", "carrier_id"):
            if doc.get(key):
                doc[key] = str(doc[key])
