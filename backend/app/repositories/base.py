"""Couche d'accès à MongoDB (Pymongo Async / Motor).

Tous les accès de données passent par ici. Règle absolue : chaque requête
est filtrée par `account_id` — l'isolation inter-comptes (cahier §5, règle 5)
existe ici, pas dans les routes.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorCollection as AsyncCollection
from motor.motor_asyncio import AsyncIOMotorDatabase as AsyncDatabase
from pymongo import ASCENDING, DESCENDING


def oid(id: Optional[str]) -> Optional[object]:
    """Convertit un str vers ObjectId sans erreur silencieuse."""
    from bson import ObjectId

    if id is None:
        return None
    return ObjectId(id)


class Database:
    """Regroupe les collections nommées de la base. Facilité d'injection dans les services."""

    def __init__(self, db: AsyncDatabase):
        self.raw: AsyncDatabase = db
        self.accounts: AsyncCollection = db["accounts"]
        self.users: AsyncCollection = db["users"]
        self.categories: AsyncCollection = db["categories"]
        self.products: AsyncCollection = db["products"]
        self.stock_movements: AsyncCollection = db["stock_movements"]
        self.login_attempts: AsyncCollection = db["login_attempts"]
        # --- Module Achats & coûts d'acquisition (spéc. §3-§15) ---
        self.suppliers: AsyncCollection = db["suppliers"]
        self.carriers: AsyncCollection = db["carriers"]
        self.purchases: AsyncCollection = db["purchases"]
        self.purchase_expenses: AsyncCollection = db["purchase_expenses"]
        self.purchase_payments: AsyncCollection = db["purchase_payments"]
        self.receptions: AsyncCollection = db["receptions"]
        self.cost_history: AsyncCollection = db["cost_history"]
        self.import_shipments: AsyncCollection = db["import_shipments"]
        self.currencies: AsyncCollection = db["currencies"]
        self.exchange_rates: AsyncCollection = db["exchange_rates"]
        self.customers: AsyncCollection = db["customers"]
        self.sales: AsyncCollection = db["sales"]

    @staticmethod
    def oid(id: Optional[str]) -> Optional[object]:
        """Convertit un str vers ObjectId sans erreur silencieuse."""
        from bson import ObjectId

        if id is None:
            return None
        return ObjectId(id)

    @staticmethod
    def new_id() -> str:
        return str(uuid.uuid4())

    @staticmethod
    def now() -> datetime:
        return datetime.now(timezone.utc)

    async def ensure_indexes(self) -> None:
        """Idempotent (architecture §3). Les index documentent les requêtes prévues."""
        await self.users.create_index("email", unique=True)
        await self.products.create_index([("account_id", ASCENDING), ("sku", ASCENDING)], unique=True)
        await self.products.create_index([("account_id", ASCENDING), ("category_id", ASCENDING)])
        await self.products.create_index([("account_id", ASCENDING), ("quantity", ASCENDING)])
        await self.stock_movements.create_index([("account_id", ASCENDING), ("created_at", DESCENDING)])
        await self.stock_movements.create_index([("account_id", ASCENDING), ("product_id", ASCENDING)])
        await self.categories.create_index([("account_id", ASCENDING)])
        # Nom de catégorie unique par compte, insensible à la casse (cahier §5).
        # L'index est le garde-fou final contre la course check-then-act ; les
        # collisions levées par l'insertion sont converties en `CATEGORY_EXISTS`.
        await self.categories.create_index(
            [("account_id", ASCENDING), ("name", ASCENDING)],
            unique=True,
            collation={"locale": "en", "strength": 2},
        )
        await self.login_attempts.create_index("email")
        await self.login_attempts.create_index("expires_at", expireAfterSeconds=0)
        # --- Module Achats & coûts d'acquisition : index additifs, isolés par compte ---
        await self.suppliers.create_index([("account_id", ASCENDING), ("name", ASCENDING)], unique=True,
                                          collation={"locale": "en", "strength": 2})
        await self.carriers.create_index([("account_id", ASCENDING), ("name", ASCENDING)], unique=True,
                                         collation={"locale": "en", "strength": 2})
        await self.purchases.create_index([("account_id", ASCENDING), ("created_at", DESCENDING)])
        await self.purchases.create_index([("account_id", ASCENDING), ("supplier_id", ASCENDING)])
        await self.purchases.create_index([("account_id", ASCENDING), ("status", ASCENDING)])
        await self.purchase_expenses.create_index([("account_id", ASCENDING), ("purchase_id", ASCENDING)])
        await self.purchase_payments.create_index([("account_id", ASCENDING), ("purchase_id", ASCENDING)])
        await self.receptions.create_index([("account_id", ASCENDING), ("purchase_id", ASCENDING)])
        await self.cost_history.create_index([("account_id", ASCENDING), ("product_id", ASCENDING)])
        await self.import_shipments.create_index([("account_id", ASCENDING), ("status", ASCENDING)])
        await self.exchange_rates.create_index([("account_id", ASCENDING), ("currency", ASCENDING)], unique=True)
        await self.customers.create_index([("account_id", ASCENDING), ("phone", ASCENDING)])
        await self.customers.create_index([("account_id", ASCENDING), ("name", ASCENDING)])
        await self.sales.create_index([("account_id", ASCENDING), ("created_at", DESCENDING)])
        await self.sales.create_index([("account_id", ASCENDING), ("customer_id", ASCENDING)])
