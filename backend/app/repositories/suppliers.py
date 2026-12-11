"""Fournisseurs (spec §3) : CRUD + historiques et soldes calculés.

Le solde dû au fournisseur n'est JAMAIS stocké : il est calculé à la volée
sur les achats (valeur XOF) et les paiements `supplier`.
"""

from typing import List, Optional

from app.repositories.base import Database


class SupplierRepository:
    """Toutes les lectures/écritures sont bornées à `account_id`."""

    def __init__(self, db: Database):
        self.db = db
        self.coll = db.raw["suppliers"]

    async def _build(self, account_id: str, **fields) -> dict:
        now = self.db.now()
        doc = {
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
        return doc

    async def create(self, account_id: str, **fields) -> dict:
        doc = await self._build(account_id, **fields)
        result = await self.coll.insert_one(doc)
        doc["_id"] = str(result.inserted_id)
        return doc

    async def get(self, supplier_id: str, account_id: str, active_only: bool = True) -> Optional[dict]:
        query = {"_id": self.db.oid(supplier_id), "account_id": account_id}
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
        cursor = (
            self.coll.find(query)
            .sort([("created_at", -1), ("name", 1)])
            .skip(skip)
            .limit(page_size)
        )
        docs = await cursor.to_list(length=page_size)
        for doc in docs:
            doc["_id"] = str(doc["_id"])
        return docs

    async def update(self, supplier_id: str, account_id: str, **fields) -> Optional[dict]:
        set_doc = {k: fields[k] for k in ("name", "phone", "email", "address", "notes", "active") if k in fields}
        set_doc["updated_at"] = self.db.now()
        result = await self.coll.update_one(
            {"_id": self.db.oid(supplier_id), "account_id": account_id}, {"$set": set_doc}
        )
        if result.matched_count == 0:
            return None
        return await self.get(supplier_id, account_id, active_only=False)

    async def delete(self, supplier_id: str, account_id: str) -> bool:
        result = await self.coll.delete_one({"_id": self.db.oid(supplier_id), "account_id": account_id})
        return result.deleted_count > 0

    async def has_purchases(self, supplier_id: str, account_id: str) -> bool:
        return await self.db.purchases.count_documents(
            {"account_id": account_id, "supplier_id": self.db.oid(supplier_id)}
        ) > 0

    # --- Soldes calculés (jamais stockés) -----------------------------------
    async def balances(self, account_id: str, supplier_id: Optional[str] = None) -> dict:
        """`{ supplier_id: {purchased_xof, paid_xof, due_xof, purchase_count} }`."""
        match = {"account_id": account_id}
        if supplier_id:
            match["supplier_id"] = self.db.oid(supplier_id)
        purchased = [
            {"$match": match},
            {"$group": {"_id": "$supplier_id", "purchased_xof": {"$sum": "$total_xof"}, "purchase_count": {"$sum": 1}}},
        ]
        paid = [
            {"$match": {"account_id": account_id, "payee_kind": "supplier"}},
            {"$group": {"_id": "$payee_id", "paid_xof": {"$sum": "$amount_xof"}}},
        ]
        p_cursor = await self.db.purchases.aggregate(purchased).to_list(length=100_000)
        pa_cursor = await self.db.purchase_payments.aggregate(paid).to_list(length=100_000)
        result: dict = {}
        for row in p_cursor:
            key = str(row["_id"])
            result[key] = {
                "purchased_xof": row["purchased_xof"],
                "paid_xof": 0.0,
                "purchase_count": row["purchase_count"],
            }
        for row in pa_cursor:
            key = str(row["_id"])
            result.setdefault(key, {"purchased_xof": 0.0, "paid_xof": 0.0, "purchase_count": 0})
            result[key]["paid_xof"] = row["paid_xof"]
        for key, val in result.items():
            val["due_xof"] = max(0.0, val["purchased_xof"] - val["paid_xof"])
        return result
