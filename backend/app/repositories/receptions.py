"""Réceptions (spec §10, §12) et historique de coût (immuable).

Une réception est rattachée à un achat. Sa validation est atomique :
mouvements de stock entrants + réactualisation du CMP + entrée dans le
historique de coût, le tout dans la même transaction (cf. service).
"""

from typing import List, Optional

try:
    from motor.motor_asyncio import AsyncIOMotorClientSession as ClientSession
except ImportError:  # pragma: no cover
    ClientSession = None  # type: ignore[assignment]

from app.repositories.base import Database


class ReceptionRepository:
    def __init__(self, db: Database):
        self.db = db
        self.coll = db.raw["receptions"]
        self.cost_history = db.raw["cost_history"]

    # --- Réceptions ---------------------------------------------------------
    async def create(self, doc: dict, *, session: Optional[ClientSession] = None) -> dict:
        result = await self.coll.insert_one(doc, session=session)
        doc["_id"] = str(result.inserted_id)
        return doc

    async def get(self, reception_id: str, account_id: str) -> Optional[dict]:
        doc = await self.coll.find_one({"_id": self.db.oid(reception_id), "account_id": account_id})
        if doc:
            self._stringify(doc)
        return doc

    async def list_for_purchase(self, purchase_id: str, account_id: str) -> List[dict]:
        cursor = await self.coll.find(
            {"account_id": account_id, "purchase_id": self.db.oid(purchase_id)},
            sort=[("created_at", -1)],
        ).to_list(length=1000)
        for doc in cursor:
            self._stringify(doc)
        return cursor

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

    async def received_quantity(self, purchase_id: str, account_id: str) -> int:
        """Somme des unités validement reçues (saines) sur le dossier, toutes réceptions validées confondues."""
        pipeline = [
            {"$match": {"account_id": account_id, "purchase_id": self.db.oid(purchase_id), "status": "validated"}},
            {"$unwind": "$lines"},
            {"$group": {"_id": None, "total": {"$sum": "$lines.received_quantity"}}},
        ]
        result = await self.coll.aggregate(pipeline).to_list(length=1)
        return result[0]["total"] if result else 0

    # --- Historique de coût (immuable) --------------------------------------
    async def add_cost_history(
        self,
        *,
        account_id: str,
        product_id: str,
        purchase_id: Optional[str],
        reception_id: Optional[str],
        kind: str,
        quantity: int,
        unit_cost_xof: float,
        cmp_before_xof: float,
        cmp_after_xof: float,
        notes: Optional[str] = None,
        created_by: str = "",
        session: Optional[ClientSession] = None,
    ) -> dict:
        doc = {
            "account_id": account_id,
            "product_id": self.db.oid(product_id),
            "purchase_id": self.db.oid(purchase_id) if purchase_id else None,
            "reception_id": self.db.oid(reception_id) if reception_id else None,
            "kind": kind,
            "quantity": quantity,
            "unit_cost_xof": unit_cost_xof,
            "cmp_before_xof": cmp_before_xof,
            "cmp_after_xof": cmp_after_xof,
            "notes": notes,
            "created_at": self.db.now(),
            "created_by": created_by,
        }
        result = await self.cost_history.insert_one(doc, session=session)
        doc["_id"] = str(result.inserted_id)
        return doc

    async def cost_history_for_product(
        self,
        product_id: str,
        account_id: str,
        *,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[List[dict], int]:
        query = {"account_id": account_id, "product_id": self.db.oid(product_id)}
        total = await self.cost_history.count_documents(query)
        skip = (max(page, 1) - 1) * page_size
        cursor = self.cost_history.find(query).sort([("created_at", -1), ("_id", -1)]).skip(skip).limit(page_size)
        docs = await cursor.to_list(length=page_size)
        for doc in docs:
            self._stringify(doc)
        return docs, total

    @staticmethod
    def _stringify(doc: dict) -> None:
        doc["_id"] = str(doc["_id"])
        for key in ("purchase_id", "product_id", "reception_id", "user_id"):
            if doc.get(key):
                doc[key] = str(doc[key])
