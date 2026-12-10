from typing import Optional

from app.models.movement import MovementType
from app.repositories.base import Database

try:
    from motor.motor_asyncio import AsyncIOMotorClientSession as ClientSession
except ImportError:  # pragma: no cover
    ClientSession = None  # type: ignore[assignment]


class MovementRepository:
    """Lecture/écriture des mouvements de stock (immuables — cahier §5).

    Aucun `update` ni `delete` : une correction passe par un mouvement inverse.
    """

    def __init__(self, db: Database):
        self.db = db

    async def create(
        self,
        *,
        account_id: str,
        product_id: str,
        user_id: str,
        type: MovementType,
        quantity: int,
        previous_quantity: int,
        new_quantity: int,
        reason: Optional[str] = None,
        session: Optional[ClientSession] = None,
    ) -> dict:
        doc = {
            "account_id": account_id,
            "product_id": self.db.oid(product_id),
            "user_id": self.db.oid(user_id),
            "type": type.value,
            "quantity": quantity,
            "previous_quantity": previous_quantity,
            "new_quantity": new_quantity,
            "reason": reason,
            "created_at": self.db.now(),
        }
        result = await self.db.stock_movements.insert_one(doc, session=session)
        doc["_id"] = str(result.inserted_id)
        return doc

    async def list_for_product(
        self,
        product_id: str,
        account_id: str,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        query = {
            "account_id": account_id,
            "product_id": self.db.oid(product_id),
        }
        total = await self.db.stock_movements.count_documents(query)
        skip = (max(page, 1) - 1) * page_size
        cursor = (
            self.db.stock_movements.find(query)
            .sort([("created_at", -1), ("_id", -1)])
            .skip(skip)
            .limit(page_size)
        )
        docs = await cursor.to_list(length=page_size)
        for doc in docs:
            doc["_id"] = str(doc["_id"])
            doc["product_id"] = str(doc["product_id"])
            doc["user_id"] = str(doc["user_id"])
        return docs, total

    async def list_recent(
        self,
        account_id: str,
        *,
        limit: int = 20,
    ) -> list[dict]:
        cursor = (
            self.db.stock_movements.find({"account_id": account_id})
            .sort([("created_at", -1), ("_id", -1)])
            .limit(limit)
        )
        docs = await cursor.to_list(length=limit)
        for doc in docs:
            doc["_id"] = str(doc["_id"])
            doc["product_id"] = str(doc["product_id"])
            doc["user_id"] = str(doc["user_id"])
        return docs
