"""Service mouvements de stock (entrées/sorties).

Règles métier (cahier §5) :
1. Quantité jamais négative.
2. Sortie <= stock disponible.
3. Atomicité : mouvement + mise à jour stock dans une transaction MongoDB.
4. Mouvement lié à l'utilisateur + au compte.
5. Isolation inter-comptes.
6. SKU unique par compte (géré au niveau produit).
7. Quantités strictement positives.
8. Prix >= 0 (2 décimales) — géré par Pydantic.
9. Produit avec historique jamais supprimé physiquement — géré au niveau produit.
10. Contrôle serveur (ce service).
"""

import asyncio
from typing import Optional

from pymongo import ReturnDocument
from pymongo.errors import OperationFailure

from app.core.errors import conflict, not_found
from app.models.movement import MovementType
from app.repositories import Database, MovementRepository, ProductRepository

# Nombre maximal de tentatives en cas de conflit d'écriture transitoire
# (règle 3) : deux transactions concurrentes sur le même produit.
_MAX_TX_ATTEMPTS = 30


def _is_retryable(exc: Exception) -> bool:
    """Un conflit d'écriture transitoire (WriteConflict / code 112) se rejoue ;
    dans cette version de PyMongo, il se signale par l'error label
    `TransientTransactionError` posé sur l'`OperationFailure`."""
    return isinstance(exc, OperationFailure) and (
        exc.code == 112 or exc.has_error_label("TransientTransactionError")
    )


class MovementService:
    def __init__(self, db: Database):
        self.db = db
        self.movements = MovementRepository(db)
        self.products = ProductRepository(db)

    async def create(
        self,
        account_id: str,
        user_id: str,
        product_id: str,
        movement_type: MovementType,
        quantity: int,
        reason: Optional[str] = None,
    ) -> dict:
        # Vérifications hors transaction : 404 rapide + règle "raison obligatoire".
        if await self.products.get(product_id, account_id, active_only=False) is None:
            raise not_found("Produit introuvable.")
        if movement_type == MovementType.OUT and not reason:
            raise conflict("Une raison est obligatoire pour une sortie de stock.", code="REASON_REQUIRED")

        delta = quantity if movement_type == MovementType.IN else -quantity
        last_error: Optional[Exception] = None

        for attempt in range(_MAX_TX_ATTEMPTS):
            try:
                movement = await self._apply_in_transaction(
                    account_id, user_id, product_id, movement_type, delta, quantity, reason
                )
                return self._public(movement)
            except Exception as exc:
                if not _is_retryable(exc):
                    raise
                # Conflit d'écriture transitoire : on rejoue la transaction
                # complète. Le calcul est refait à l'intérieur (garde atomique),
                # donc le rejeu n'a aucun effet de bord.
                last_error = exc
                await asyncio.sleep(0.01 * (attempt + 1))

        # Conflit persistant au-delà de la limite : on laisse perler l'erreur
        # (handler générique 500), jamais de mouvement incohérent.
        raise last_error  # type: ignore[misc]

    async def _apply_in_transaction(
        self,
        account_id: str,
        user_id: str,
        product_id: str,
        movement_type: MovementType,
        delta: int,
        quantity: int,
        reason: Optional[str],
    ) -> dict:
        async with await self.db.raw.client.start_session() as session:
            async with session.start_transaction():
                oid = self.db.oid(product_id)
                # Garde atomique DANS la transaction (règle 2) : une sortie
                # n'est appliquée que si `quantity` >= demande ; deux sorties
                # concurrentes ne peuvent donc pas lire le même stock.
                if movement_type == MovementType.OUT:
                    query = {"_id": oid, "account_id": account_id, "quantity": {"$gte": quantity}}
                else:
                    query = {"_id": oid, "account_id": account_id}

                updated = await self.db.products.find_one_and_update(
                    query,
                    {"$inc": {"quantity": delta}, "$set": {"updated_at": self.db.now()}},
                    return_document=ReturnDocument.AFTER,
                    session=session,
                )
                if updated is None:
                    if movement_type == MovementType.OUT:
                        current = await self.db.products.find_one(
                            {"_id": oid, "account_id": account_id}, session=session
                        )
                        available = current.get("quantity", 0) if current else 0
                        raise conflict(
                            f"Stock insuffisant : {available} disponible(s), {quantity} demandé(s).",
                            code="INSUFFICIENT_STOCK",
                        )
                    raise not_found("Produit introuvable.")

                new_qty = updated["quantity"]
                previous_qty = new_qty - delta

                # Le mouvement est inséré dans la même transaction (atome règle 3).
                movement = await self.movements.create(
                    account_id=account_id,
                    product_id=product_id,
                    user_id=user_id,
                    type=movement_type,
                    quantity=quantity,
                    previous_quantity=previous_qty,
                    new_quantity=new_qty,
                    reason=reason,
                    session=session,
                )
                return movement

    async def list_for_product(
        self,
        product_id: str,
        account_id: str,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        product = await self.products.get(product_id, account_id, active_only=False)
        if product is None:
            raise not_found("Produit introuvable.")
        docs, total = await self.movements.list_for_product(product_id, account_id, page=page, page_size=page_size)
        return [self._public(d) for d in docs], total

    async def list_recent(self, account_id: str, limit: int = 20) -> list[dict]:
        docs = await self.movements.list_recent(account_id, limit=limit)
        return [self._public(d) for d in docs]

    @staticmethod
    def _public(doc: dict) -> dict:
        out = dict(doc)
        out["id"] = out.pop("_id")
        out["product_id"] = out.get("product_id")
        out["user_id"] = out.get("user_id")
        return out
