"""Repository des ventes clients."""

import re
from typing import List, Optional

from app.repositories.base import Database

try:
    from motor.motor_asyncio import AsyncIOMotorClientSession as ClientSession
except ImportError:  # pragma: no cover
    ClientSession = None  # type: ignore[assignment]


class SaleRepository:
    def __init__(self, db: Database):
        self.db = db
        self.coll = db.sales

    async def next_reference(self, account_id: str) -> str:
        now = self.db.now()
        prefix = f"VNT-{now:%Y}-"
        cursor = (
            self.coll.find(
                {"account_id": account_id, "reference": {"$regex": f"^{prefix}"}},
                {"reference": 1},
            )
            .sort("reference", -1)
            .limit(1)
        )
        last = await cursor.to_list(length=1)
        seq = int(last[0]["reference"].rsplit("-", 1)[-1]) + 1 if last else 1
        return f"{prefix}{seq:04d}"

    async def create(self, doc: dict, *, session: Optional[ClientSession] = None) -> dict:
        result = await self.coll.insert_one(doc, session=session)
        doc["_id"] = result.inserted_id
        self._stringify(doc)
        return doc

    async def get(self, sale_id: str, account_id: str) -> Optional[dict]:
        doc = await self.coll.find_one({"_id": self.db.oid(sale_id), "account_id": account_id})
        if doc:
            self._stringify(doc)
        return doc

    async def list(
        self,
        account_id: str,
        *,
        search: Optional[str] = None,
        status: Optional[str] = None,
        customer_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[List[dict], int]:
        query: dict = {"account_id": account_id}
        if status:
            query["status"] = status
        if customer_id:
            query["customer_id"] = self.db.oid(customer_id)
        if search and search.strip():
            rx = {"$regex": re.escape(search.strip()), "$options": "i"}
            query["$or"] = [
                {"reference": rx},
                {"customer_name": rx},
                {"customer_phone": rx},
            ]
        total = await self.coll.count_documents(query)
        skip = (max(page, 1) - 1) * page_size
        cursor = self.coll.find(query).sort([("created_at", -1), ("_id", -1)]).skip(skip).limit(page_size)
        docs = await cursor.to_list(length=page_size)
        for d in docs:
            self._stringify(d)
        return docs, total

    @staticmethod
    def _stringify(doc: dict) -> None:
        doc["_id"] = str(doc["_id"])
        doc["id"] = doc["_id"]
        for key in ("user_id", "customer_id"):
            if doc.get(key):
                doc[key] = str(doc[key])
        for line in doc.get("lines") or []:
            if line.get("product_id"):
                line["product_id"] = str(line["product_id"])
