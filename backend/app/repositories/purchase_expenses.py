"""Dépenses libres (spec §6, §11, §12).

Une dépense est rattachée à un achat. Elle peut être incorporable au coût
d'acquisition (`allocable`) et répartie selon une méthode (valeur / quantité /
poids / volume / affectation directe). La répartition réelle se fait au
moment de la réception (cf. service) ; ici, seule la déclaration est tenue.
"""

from typing import List, Optional

try:
    from motor.motor_asyncio import AsyncIOMotorClientSession as ClientSession
except ImportError:  # pragma: no cover
    ClientSession = None  # type: ignore[assignment]

from app.repositories.base import Database


class PurchaseExpenseRepository:
    def __init__(self, db: Database):
        self.db = db
        self.coll = db.raw["purchase_expenses"]

    async def create(
        self,
        *,
        doc: dict,
        session: Optional[ClientSession] = None,
    ) -> dict:
        result = await self.coll.insert_one(doc, session=session)
        doc["_id"] = str(result.inserted_id)
        return doc

    async def list_for_purchase(self, purchase_id: str, account_id: str) -> List[dict]:
        cursor = await self.coll.find(
            {"account_id": account_id, "purchase_id": self.db.oid(purchase_id)}
        ).to_list(length=1000)
        for doc in cursor:
            self._stringify(doc)
        return cursor

    async def get(self, expense_id: str, account_id: str) -> Optional[dict]:
        doc = await self.coll.find_one({"_id": self.db.oid(expense_id), "account_id": account_id})
        if doc:
            self._stringify(doc)
        return doc

    async def update(self, expense_id: str, account_id: str, set_doc: dict, *, session: Optional[ClientSession] = None) -> Optional[dict]:
        result = await self.coll.update_one(
            {"_id": self.db.oid(expense_id), "account_id": account_id}, {"$set": set_doc}
        )
        if result.matched_count == 0:
            return None
        return await self.get(expense_id, account_id)

    async def delete(self, expense_id: str, account_id: str, *, session: Optional[ClientSession] = None) -> bool:
        result = await self.coll.delete_one(
            {"_id": self.db.oid(expense_id), "account_id": account_id}, session=session
        )
        return result.deleted_count > 0

    async def allocable_total_xof(self, purchase_id: str, account_id: str) -> float:
        """Somme XOF des dépenses incorporables (alimentera le CMP)."""
        pipeline = [
            {"$match": {"account_id": account_id, "purchase_id": self.db.oid(purchase_id), "allocable": True}},
            {"$group": {"_id": None, "total": {"$sum": "$amount_xof"}}},
        ]
        result = await self.coll.aggregate(pipeline).to_list(length=1)
        return result[0]["total"] if result else 0.0

    @staticmethod
    def _stringify(doc: dict) -> None:
        doc["_id"] = str(doc["_id"])
        for key in ("purchase_id", "product_id"):
            if doc.get(key):
                doc[key] = str(doc[key])
