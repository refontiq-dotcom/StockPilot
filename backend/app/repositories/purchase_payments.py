"""Paiements (spec §9) : append-only, distincts fournisseur/transitaire.

Aucun paiement ne crée de mouvement de stock. Le dépassement du dû est
rejeté (cf. service : `PAYMENT_EXCEEDS_DUE`).
"""

from typing import List, Optional

try:
    from motor.motor_asyncio import AsyncIOMotorClientSession as ClientSession
except ImportError:  # pragma: no cover
    ClientSession = None  # type: ignore[assignment]

from app.repositories.base import Database


class PurchasePaymentRepository:
    def __init__(self, db: Database):
        self.db = db
        self.coll = db.raw["purchase_payments"]

    async def create(self, doc: dict, *, session: Optional[ClientSession] = None) -> dict:
        result = await self.coll.insert_one(doc, session=session)
        doc["_id"] = str(result.inserted_id)
        return doc

    async def get(self, payment_id: str, account_id: str) -> Optional[dict]:
        doc = await self.coll.find_one({"_id": self.db.oid(payment_id), "account_id": account_id})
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

    async def total_paid_xof(
        self,
        purchase_id: str,
        account_id: str,
        payee_kind: Optional[str] = None,
        *,
        session: Optional[ClientSession] = None,
    ) -> float:
        query: dict = {"account_id": account_id, "purchase_id": self.db.oid(purchase_id)}
        if payee_kind:
            query["payee_kind"] = payee_kind
        pipeline = [{"$match": query}, {"$group": {"_id": None, "total": {"$sum": "$amount_xof"}}}]
        result = await self.coll.aggregate(pipeline, session=session).to_list(length=1)
        return result[0]["total"] if result else 0.0

    @staticmethod
    def _stringify(doc: dict) -> None:
        doc["_id"] = str(doc["_id"])
        for key in ("purchase_id", "payee_id", "created_by"):
            if doc.get(key):
                doc[key] = str(doc[key])
