from typing import Optional

from app.repositories.base import Database


class CategoryRepository:
    """Toutes les lectures/écritures sont bornées à `account_id`."""

    def __init__(self, db: Database):
        self.db = db

    async def create(self, account_id: str, name: str) -> dict:
        doc = {"account_id": account_id, "name": name, "created_at": self.db.now()}
        result = await self.db.categories.insert_one(doc)
        doc["_id"] = str(result.inserted_id)
        return doc

    async def get(self, category_id: str, account_id: str) -> Optional[dict]:
        doc = await self.db.categories.find_one(
            {"_id": self.db.oid(category_id), "account_id": account_id}
        )
        if doc:
            doc["_id"] = str(doc["_id"])
        return doc

    async def list(self, account_id: str, with_count: bool = True) -> list[dict]:
        query = {"account_id": account_id}
        if with_count:
            pipeline = [
                {"$match": query},
                {
                    "$lookup": {
                        "from": "products",
                        "localField": "_id",
                        "foreignField": "category_id",
                        "as": "_products",
                    }
                },
                {"$project": {"_id": 1, "account_id": 1, "name": 1, "created_at": 1, "product_count": {"$size": "$_products"}}},
            ]
            cursor = await self.db.categories.aggregate(pipeline).to_list(length=10_000)
        else:
            cursor = await self.db.categories.find(query).to_list(length=10_000)
        for doc in cursor:
            doc["_id"] = str(doc["_id"])
        return cursor

    async def find_by_name(self, account_id: str, name: str, exclude_id: Optional[str] = None) -> Optional[dict]:
        query = {"account_id": account_id, "name": {"$regex": f"^{name}$", "$options": "i"}}
        if exclude_id:
            query["_id"] = {"$ne": self.db.oid(exclude_id)}
        return await self.db.categories.find_one(query)

    async def update(self, category_id: str, account_id: str, name: str) -> Optional[dict]:
        result = await self.db.categories.update_one(
            {"_id": self.db.oid(category_id), "account_id": account_id},
            {"$set": {"name": name}},
        )
        if result.matched_count == 0:
            return None
        return await self.get(category_id, account_id)

    async def delete(self, category_id: str, account_id: str) -> bool:
        result = await self.db.categories.delete_one(
            {"_id": self.db.oid(category_id), "account_id": account_id}
        )
        return result.deleted_count > 0

    async def product_count(self, category_id: str, account_id: str) -> int:
        return await self.db.products.count_documents(
            {"account_id": account_id, "category_id": self.db.oid(category_id), "active": True}
        )
