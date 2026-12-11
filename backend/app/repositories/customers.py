"""Repository des clients du vendeur (isolation par `account_id`)."""

import re
from typing import List, Optional

from app.repositories.base import Database

try:
    from motor.motor_asyncio import AsyncIOMotorClientSession as ClientSession
except ImportError:  # pragma: no cover
    ClientSession = None  # type: ignore[assignment]


class CustomerRepository:
    def __init__(self, db: Database):
        self.db = db
        self.coll = db.customers

    async def create(
        self,
        account_id: str,
        *,
        name: str,
        phone: str,
        notes: Optional[str] = None,
        session: Optional[ClientSession] = None,
    ) -> dict:
        now = self.db.now()
        doc = {
            "account_id": account_id,
            "name": name.strip(),
            "phone": phone.strip(),
            "notes": notes.strip() if notes else None,
            "sales_count": 0,
            "total_spent_xof": 0.0,
            "last_sale_at": None,
            "created_at": now,
            "updated_at": now,
        }
        result = await self.coll.insert_one(doc, session=session)
        doc["_id"] = result.inserted_id
        self._stringify(doc)
        return doc

    async def find_by_phone(self, account_id: str, phone: str) -> Optional[dict]:
        cleaned = phone.strip()
        if not cleaned:
            return None
        doc = await self.coll.find_one({"account_id": account_id, "phone": cleaned})
        if doc:
            self._stringify(doc)
        return doc

    async def get(self, customer_id: str, account_id: str) -> Optional[dict]:
        doc = await self.coll.find_one({"_id": self.db.oid(customer_id), "account_id": account_id})
        if doc:
            self._stringify(doc)
        return doc

    async def list(
        self,
        account_id: str,
        *,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[List[dict], int]:
        query: dict = {"account_id": account_id}
        if search and search.strip():
            rx = {"$regex": re.escape(search.strip()), "$options": "i"}
            query["$or"] = [{"name": rx}, {"phone": rx}]
        total = await self.coll.count_documents(query)
        skip = (max(page, 1) - 1) * page_size
        cursor = self.coll.find(query).sort([("last_sale_at", -1), ("created_at", -1)]).skip(skip).limit(page_size)
        docs = await cursor.to_list(length=page_size)
        for d in docs:
            self._stringify(d)
        return docs, total

    async def update(self, customer_id: str, account_id: str, **fields) -> Optional[dict]:
        set_doc = {k: (v.strip() if isinstance(v, str) else v) for k, v in fields.items() if v is not None}
        set_doc["updated_at"] = self.db.now()
        res = await self.coll.update_one(
            {"_id": self.db.oid(customer_id), "account_id": account_id},
            {"$set": set_doc},
        )
        if res.matched_count == 0:
            return None
        return await self.get(customer_id, account_id)

    async def record_sale(
        self,
        customer_id: str,
        account_id: str,
        amount_xof: float,
        *,
        name: Optional[str] = None,
        session: Optional[ClientSession] = None,
    ) -> None:
        now = self.db.now()
        set_doc: dict = {"last_sale_at": now, "updated_at": now}
        if name and name.strip():
            set_doc["name"] = name.strip()
        await self.coll.update_one(
            {"_id": self.db.oid(customer_id), "account_id": account_id},
            {"$inc": {"sales_count": 1, "total_spent_xof": float(amount_xof)}, "$set": set_doc},
            session=session,
        )

    @staticmethod
    def _stringify(doc: dict) -> None:
        doc["_id"] = str(doc["_id"])
        doc["id"] = doc["_id"]
