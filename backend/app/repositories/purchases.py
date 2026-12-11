"""Achats (spec §5, §7, §8).

Le dossier d'achat est le parent des lignes, dépenses et paiements. Sa
création n'augmente PAS le stock (règle §5). Les écritures atomiques
(lignes + dépenses + paiements) passent dans une transaction Mongo, comme
le reste du module (cf. `movement_service._apply_in_transaction`).
"""

from typing import List, Optional

try:
    from motor.motor_asyncio import AsyncIOMotorClientSession as ClientSession
except ImportError:  # pragma: no cover
    ClientSession = None  # type: ignore[assignment]

from app.repositories.base import Database


class PurchaseRepository:
    """Toutes les lectures/écritures sont bornées à `account_id`."""

    def __init__(self, db: Database):
        self.db = db
        self.coll = db.raw["purchases"]
        self.expenses_coll = db.raw["purchase_expenses"]
        self.payments_coll = db.raw["purchase_payments"]

    # --- Identifiants -------------------------------------------------------
    async def next_reference(self, account_id: str) -> str:
        """Référence auto (ex. `ACH-2026-0007`), bornée au compte et au millésime."""
        now = self.db.now()
        prefix = f"ACH-{now:%Y}-"
        # Compteur par compte + année : le max de la suite de référence + 1.
        cursor = (
            self.coll.find({"account_id": account_id, "reference": {"$regex": f"^ACH-{now:%Y}-"}}, {"reference": 1})
            .sort("reference", -1)
            .limit(1)
        )
        last = await cursor.to_list(length=1)
        seq = int(last[0]["reference"].rsplit("-", 1)[-1]) + 1 if last else 1
        return f"{prefix}{seq:04d}"

    # --- Écritures ----------------------------------------------------------
    async def create(self, doc: dict, *, session: Optional[ClientSession] = None) -> dict:
        """Insère le dossier d'achat (les champs `account_id`/`user_id` sont déjà dans `doc`)."""
        result = await self.coll.insert_one(doc, session=session)
        doc["_id"] = result.inserted_id
        self._stringify(doc)
        return doc

    async def get(self, purchase_id: str, account_id: str) -> Optional[dict]:
        doc = await self.coll.find_one({"_id": self.db.oid(purchase_id), "account_id": account_id})
        if doc:
            self._stringify(doc)
        return doc

    async def list(
        self,
        account_id: str,
        *,
        status: Optional[str] = None,
        type: Optional[str] = None,
        supplier_id: Optional[str] = None,
        currency: Optional[str] = None,
        from_date=None,
        to_date=None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[List[dict], int]:
        query: dict = {"account_id": account_id}
        if status:
            query["status"] = status
        if type:
            query["type"] = type
        if supplier_id:
            query["supplier_id"] = self.db.oid(supplier_id)
        if currency:
            query["currency"] = currency.upper()
        if from_date or to_date:
            date_q: dict = {}
            if from_date:
                date_q["$gte"] = from_date
            if to_date:
                date_q["$lte"] = to_date
            query["order_date"] = date_q
        total = await self.coll.count_documents(query)
        skip = (max(page, 1) - 1) * page_size
        cursor = self.coll.find(query).sort([("order_date", -1), ("created_at", -1)]).skip(skip).limit(page_size)
        docs = await cursor.to_list(length=page_size)
        for doc in docs:
            self._stringify(doc)
        return docs, total

    async def count_by_status(self, account_id: str) -> dict:
        pipeline = [
            {"$match": {"account_id": account_id}},
            {"$group": {"_id": "$status", "count": {"$sum": 1}}},
        ]
        cursor = await self.coll.aggregate(pipeline).to_list(length=50)
        return { (row["_id"] or "draft"): row["count"] for row in cursor }

    async def update(
        self,
        purchase_id: str,
        account_id: str,
        set_doc: dict,
        *,
        session: Optional[ClientSession] = None,
    ) -> Optional[dict]:
        result = await self.coll.update_one(
            {"_id": self.db.oid(purchase_id), "account_id": account_id},
            {"$set": set_doc},
            session=session,
        )
        if result.matched_count == 0:
            return None
        return await self.get(purchase_id, account_id)

    async def set_status(self, purchase_id: str, account_id: str, status: str, *, session: Optional[ClientSession] = None) -> Optional[dict]:
        now = self.db.now()
        update: dict = {"status": status}
        if status == "received":
            update["received_at"] = now
        return await self.update(purchase_id, account_id, update, session=session)

    # --- Lignes (relecture pour répartition) --------------------------------
    async def lines(self, purchase_id: str, account_id: str) -> List[dict]:
        doc = await self.get(purchase_id, account_id)
        return doc.get("lines", []) if doc else []

    # --- Agrégats pour le dashboard (spec §14) ------------------------------
    async def totals(self, account_id: str, *, from_date=None, to_date=None) -> dict:
        match: dict = {"account_id": account_id, "status": {"$ne": "cancelled"}}
        if from_date or to_date:
            date_q: dict = {}
            if from_date:
                date_q["$gte"] = from_date
            if to_date:
                date_q["$lte"] = to_date
            match["order_date"] = date_q
        pipeline = [
            {"$match": match},
            {"$group": {"_id": None, "total_xof": {"$sum": "$total_xof"}}},
        ]
        result = await self.coll.aggregate(pipeline).to_list(length=1)
        return {"total_xof": result[0]["total_xof"] if result else 0.0}

    @staticmethod
    def _stringify(doc: dict) -> None:
        doc["_id"] = str(doc["_id"])
        doc["id"] = doc["_id"]
        for key in ("supplier_id", "carrier_id", "user_id"):
            if doc.get(key):
                doc[key] = str(doc[key])
        for line in doc.get("lines") or []:
            if line.get("product_id"):
                line["product_id"] = str(line["product_id"])
