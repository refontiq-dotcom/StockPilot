import re
from typing import Optional

from pymongo import ASCENDING, DESCENDING

from app.repositories.base import Database


class ProductRepository:
    """Toutes les lectures/écritures sont bornées à `account_id`."""

    def __init__(self, db: Database):
        self.db = db

    async def create(self, account_id: str, **fields) -> dict:
        doc = {
            "account_id": account_id,
            "category_id": (self.db.oid(fields["category_id"]) if fields.get("category_id") else None),
            "name": fields["name"],
            "sku": fields["sku"].strip().upper(),
            "description": fields.get("description"),
            "purchase_price": fields["purchase_price"],
            "selling_price": fields["selling_price"],
            "quantity": fields.get("quantity", 0),
            "minimum_quantity": fields.get("minimum_quantity", 0),
            # Physiques (allocation poids/volume, module Achats) — optionnels,
            # additifs : absents sur les anciens documents (défauts par produit).
            "weight_kg": fields.get("weight_kg"),
            "volume_m3": fields.get("volume_m3"),
            "active": True,
            "created_at": self.db.now(),
            "updated_at": self.db.now(),
        }
        result = await self.db.products.insert_one(doc)
        doc["_id"] = str(result.inserted_id)
        return doc

    async def get(self, product_id: str, account_id: str, active_only: bool = True) -> Optional[dict]:
        query = {"_id": self.db.oid(product_id), "account_id": account_id}
        if active_only:
            query["active"] = True
        doc = await self.db.products.find_one(query)
        if doc:
            doc["_id"] = str(doc["_id"])
        return doc

    async def list(
        self,
        account_id: str,
        *,
        search: Optional[str] = None,
        category_id: Optional[str] = None,
        active_only: bool = True,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """Retourne (documents paginés, nombre total)."""
        query: dict = {"account_id": account_id}
        if active_only:
            query["active"] = True
        if category_id:
            query["category_id"] = self.db.oid(category_id)
        if search:
            # Recherche sur le nom (insensible à la casse) ou le SKU (stocké en majuscules).
            escaped = re.escape(search.strip())
            regex = {"$regex": escaped, "$options": "i"}
            query["$or"] = [{"name": regex}, {"sku": regex}]
        if status == "low":
            # Stock faible : quantité > 0 ET quantité <= seuil
            query["$expr"] = {"$and": [
                {"$gt": [{"$toLong": "$quantity"}, 0]},
                {"$lte": [{"$toLong": "$quantity"}, {"$toLong": "$minimum_quantity"}]},
            ]}
        elif status == "out":
            query["quantity"] = 0

        total = await self.db.products.count_documents(query)
        skip = (max(page, 1) - 1) * page_size
        cursor = (
            self.db.products.find(query)
            .sort([("updated_at", DESCENDING), ("created_at", DESCENDING)])
            .skip(skip)
            .limit(page_size)
        )
        docs = await cursor.to_list(length=page_size)
        for doc in docs:
            doc["_id"] = str(doc["_id"])
            doc["category_id"] = str(doc["category_id"]) if doc.get("category_id") else None
        return docs, total

    async def find_by_sku(self, account_id: str, sku: str, exclude_id: Optional[str] = None) -> Optional[dict]:
        query = {"account_id": account_id, "sku": sku.upper()}
        if exclude_id:
            query["_id"] = {"$ne": self.db.oid(exclude_id)}
        return await self.db.products.find_one(query)

    async def update(self, product_id: str, account_id: str, **fields) -> Optional[dict]:
        set_doc: dict = {}
        for key in ("name", "description", "purchase_price", "selling_price", "minimum_quantity", "weight_kg", "volume_m3"):
            if key in fields:
                set_doc[key] = fields[key]
        if "category_id" in fields:
            set_doc["category_id"] = self.db.oid(fields["category_id"])
        set_doc["updated_at"] = self.db.now()
        result = await self.db.products.update_one(
            {"_id": self.db.oid(product_id), "account_id": account_id}, {"$set": set_doc}
        )
        if result.matched_count == 0:
            return None
        return await self.get(product_id, account_id, active_only=False)

    async def set_active(self, product_id: str, account_id: str, active: bool) -> Optional[dict]:
        result = await self.db.products.update_one(
            {"_id": self.db.oid(product_id), "account_id": account_id},
            {"$set": {"active": active, "updated_at": self.db.now()}},
        )
        if result.matched_count == 0:
            return None
        return await self.get(product_id, account_id, active_only=False)

    async def has_movements(self, product_id: str, account_id: str) -> bool:
        return (
            await self.db.stock_movements.count_documents(
                {"account_id": account_id, "product_id": self.db.oid(product_id)}
            )
            > 0
        )

    async def delete(self, product_id: str, account_id: str) -> bool:
        """Suppression physique (uniquement si aucun historique de mouvement)."""
        result = await self.db.products.delete_one(
            {"_id": self.db.oid(product_id), "account_id": account_id}
        )
        return result.deleted_count > 0

    async def count(self, account_id: str, active_only: bool = True) -> int:
        query = {"account_id": account_id}
        if active_only:
            query["active"] = True
        return await self.db.products.count_documents(query)

    async def category_counts(self, account_id: str) -> dict[str, int]:
        """Nombre de produits actifs par catégorie."""
        pipeline = [
            {"$match": {"account_id": account_id, "active": True}},
            {"$group": {"_id": "$category_id", "count": {"$sum": 1}}},
        ]
        cursor = await self.db.products.aggregate(pipeline).to_list(length=10_000)
        return {str(r["_id"]): r["count"] for r in cursor if r["_id"] is not None}

    async def inventory_value(self, account_id: str) -> float:
        pipeline = [
            {"$match": {"account_id": account_id, "active": True}},
            {"$project": {"value": {"$multiply": ["$quantity", "$purchase_price"]}}},
            # `$group` exige un `_id` : on regroupe « tout le monde » avec _id = None.
            {"$group": {"_id": None, "total": {"$sum": "$value"}}},
        ]
        result = await self.db.products.aggregate(pipeline).to_list(length=1)
        return result[0]["total"] if result else 0.0

    async def low_stock_count(self, account_id: str) -> int:
        """Stock faible (quantité > 0 et <= seuil) + ruptures (quantité == 0)."""
        return await self.db.products.count_documents(
            {
                "account_id": account_id,
                "active": True,
                "$expr": {"$or": [
                    {"$eq": [{"$toLong": "$quantity"}, 0]},
                    {"$and": [
                        {"$gt": [{"$toLong": "$quantity"}, 0]},
                        {"$lte": [{"$toLong": "$quantity"}, {"$toLong": "$minimum_quantity"}]},
                    ]},
                ]},
            }
        )

    async def out_of_stock_count(self, account_id: str) -> int:
        return await self.db.products.count_documents(
            {"account_id": account_id, "active": True, "quantity": 0}
        )

    async def low_stock(self, account_id: str, limit: int = 50) -> list[dict]:
        pipeline = [
            # `$expr` n'est pas un stade de pipeline : il s'utilise dans `$match`.
            {"$match": {
                "account_id": account_id,
                "active": True,
                "$expr": {"$or": [
                    {"$eq": [{"$toLong": "$quantity"}, 0]},
                    {"$and": [
                        {"$gt": [{"$toLong": "$quantity"}, 0]},
                        {"$lte": [{"$toLong": "$quantity"}, {"$toLong": "$minimum_quantity"}]},
                    ]},
                ]},
            }},
            # Trier par marge la plus courte (rupture d'abord)
            {"$sort": {"quantity": ASCENDING, "updated_at": DESCENDING}},
            {"$limit": limit},
        ]
        docs = await self.db.products.aggregate(pipeline).to_list(length=limit)
        for doc in docs:
            doc["_id"] = str(doc["_id"])
            doc["category_id"] = str(doc["category_id"]) if doc.get("category_id") else None
        return docs
