"""Devise : catalogue global (seedé) + taux courants par compte.

Le catalogue `currencies` est global (hors tenant) : chaque compte utilise le
même ensemble de codes devise. Les taux courants par compte (collection
`exchange_rates`) sont la source de conversion à la saisie ; chaque écriture
métier en fige une copie (l'historique n'est jamais recalculé).
"""

from typing import List, Optional

from pymongo import ASCENDING
from pymongo.errors import DuplicateKeyError

from app.models.currency import DEFAULT_CURRENCIES
from app.repositories.base import Database


class CurrencyRepository:
    def __init__(self, db: Database):
        self.db = db
        self.currencies = db.raw["currencies"]
        self.rates = db.raw["exchange_rates"]

    # --- Catalogue global ---------------------------------------------------
    async def seed_catalog(self) -> None:
        """Idempotent : insère seulement les codes devises absents."""
        existing = await self.currencies.distinct("code")
        for cur in DEFAULT_CURRENCIES:
            if cur["code"] not in existing:
                try:
                    await self.currencies.insert_one(dict(cur))
                except DuplicateKeyError:
                    pass  # course : un autre démarrage l'a déjà insérée

    async def list(self) -> List[dict]:
        cursor = await self.currencies.find({"is_active": {"$ne": False}}).to_list(length=100)
        for doc in cursor:
            doc["id"] = str(doc.pop("_id", doc.get("id", "")))
        return cursor

    # --- Taux courants par compte -------------------------------------------
    async def get_rate(self, account_id: str, currency: str) -> Optional[dict]:
        """Taux courant du compte pour une devise (None si non renseigné)."""
        doc = await self.rates.find_one({"account_id": account_id, "currency": currency.upper()})
        if doc:
            doc["_id"] = str(doc["_id"])
        return doc

    async def set_rate(self, account_id: str, currency: str, rate: float, source: str = "manual") -> dict:
        """Upsert le taux courant (modifiable à tout moment ; l'impact ne porte que sur les saisies futures)."""
        now = self.db.now()
        await self.rates.update_one(
            {"account_id": account_id, "currency": currency.upper()},
            {"$set": {"rate_to_xof": rate, "source": source, "updated_at": now}},
            upsert=True,
        )
        return await self.get_rate(account_id, currency)

    async def resolve_rate(self, account_id: str, currency: str) -> Optional[float]:
        """Résout le taux à utiliser pour convertir `currency` -> XOF.

        - XOF : 1.0 (devise de référence).
        - autre : le taux courant du compte si renseigné, sinon None (le service
          exigera alors un taux explicite au moment de l'écriture).
        """
        if currency.upper() == "XOF":
            return 1.0
        doc = await self.get_rate(account_id, currency)
        return doc["rate_to_xof"] if doc else None
