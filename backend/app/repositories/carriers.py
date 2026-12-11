"""Transporteurs / transitaires (spec §4, §9).

Entité distincte du fournisseur. Le montant dû au transitaire = valeur XOF
des paiements `carrier` encaissés vs facturé. On calcule le solde sur les
paiements `carrier` et, le cas échéant, sur les lignes de transport rattachées.
"""

from typing import List, Optional

from app.repositories.base import Database


class CarrierRepository:
    def __init__(self, db: Database):
        self.db = db
        self.coll = db.raw["carriers"]

    async def _build(self, account_id: str, **fields) -> dict:
        now = self.db.now()
        return {
            "account_id": account_id,
            "name": fields["name"].strip(),
            "phone": fields.get("phone"),
            "email": fields.get("email"),
            "address": fields.get("address"),
            "notes": fields.get("notes"),
            "active": fields.get("active", True),
            "created_at": now,
            "updated_at": now,
        }

    async def create(self, account_id: str, **fields) -> dict:
        doc = await self._build(account_id, **fields)
        result = await self.coll.insert_one(doc)
        doc["_id"] = str(result.inserted_id)
        return doc

    async def get(self, carrier_id: str, account_id: str, active_only: bool = True) -> Optional[dict]:
        query = {"_id": self.db.oid(carrier_id), "account_id": account_id}
        if active_only:
            query["active"] = True
        doc = await self.coll.find_one(query)
        if doc:
            doc["_id"] = str(doc["_id"])
        return doc

    async def list(self, account_id: str, *, active_only: bool = True, page: int = 1, page_size: int = 50) -> List[dict]:
        query = {"account_id": account_id}
        if active_only:
            query["active"] = True
        skip = (max(page, 1) - 1) * page_size
        cursor = self.coll.find(query).sort([("created_at", -1), ("name", 1)]).skip(skip).limit(page_size)
        docs = await cursor.to_list(length=page_size)
        for doc in docs:
            doc["_id"] = str(doc["_id"])
        return docs

    async def update(self, carrier_id: str, account_id: str, **fields) -> Optional[dict]:
        set_doc = {k: fields[k] for k in ("name", "phone", "email", "address", "notes", "active") if k in fields}
        set_doc["updated_at"] = self.db.now()
        result = await self.coll.update_one(
            {"_id": self.db.oid(carrier_id), "account_id": account_id}, {"$set": set_doc}
        )
        if result.matched_count == 0:
            return None
        return await self.get(carrier_id, account_id, active_only=False)

    async def delete(self, carrier_id: str, account_id: str) -> bool:
        result = await self.coll.delete_one({"_id": self.db.oid(carrier_id), "account_id": account_id})
        return result.deleted_count > 0

    async def has_purchases(self, carrier_id: str, account_id: str) -> bool:
        return await self.db.purchases.count_documents(
            {"account_id": account_id, "carrier_id": self.db.oid(carrier_id)}
        ) > 0

    # --- Soldes calculés (jamais stockés) -----------------------------------
    async def balances(self, account_id: str, carrier_id: Optional[str] = None) -> dict:
        """`{ carrier_id: {paid_xof, purchase_count} }`.

        Le montant « facturé » par le transitaire est suivi par ses paiements
        (spec §9) : on expose le total encaissé et le nombre de dossiers rattachés.
        """
        match = {"account_id": account_id, "payee_kind": "carrier"}
        if carrier_id:
            match["payee_id"] = self.db.oid(carrier_id)
        paid = [
            {"$match": match},
            {"$group": {"_id": "$payee_id", "paid_xof": {"$sum": "$amount_xof"}}},
        ]
        attached = [
            {"$match": {"account_id": account_id, "carrier_id": {"$ne": None}}},
            {"$group": {"_id": "$carrier_id", "purchase_count": {"$sum": 1}}},
        ]
        p_cursor = await self.db.purchase_payments.aggregate(paid).to_list(length=100_000)
        a_cursor = await self.db.purchases.aggregate(attached).to_list(length=100_000)
        result: dict = {}
        for row in p_cursor:
            key = str(row["_id"])
            result[key] = {"paid_xof": row["paid_xof"], "purchase_count": 0}
        for row in a_cursor:
            key = str(row["_id"])
            result.setdefault(key, {"paid_xof": 0.0, "purchase_count": 0})
            result[key]["purchase_count"] = row["purchase_count"]
        return result
