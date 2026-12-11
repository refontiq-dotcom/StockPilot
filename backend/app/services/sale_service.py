"""Service des ventes clients : décrémentation atomique du stock, fidélisation et retours."""

import asyncio
from typing import Optional

from pymongo import ReturnDocument
from pymongo.errors import OperationFailure

from app.core.errors import ApiError, conflict, not_found
from app.models.movement import MovementType
from app.models.sale import SaleCreate, SaleStatus
from app.repositories import Database, MovementRepository, ProductRepository
from app.repositories.customers import CustomerRepository
from app.repositories.sales import SaleRepository

_MAX_TX_ATTEMPTS = 30


def _is_retryable(exc: Exception) -> bool:
    return isinstance(exc, OperationFailure) and (
        exc.code == 112 or exc.has_error_label("TransientTransactionError")
    )


class SaleService:
    def __init__(self, db: Database):
        self.db = db
        self.sales = SaleRepository(db)
        self.customers = CustomerRepository(db)
        self.products = ProductRepository(db)
        self.movements = MovementRepository(db)

    async def create(self, account_id: str, user_id: str, data: SaleCreate) -> dict:
        customer_name = data.customer_name.strip()
        customer_phone = data.customer_phone.strip()
        if not customer_name or not customer_phone:
            raise ApiError("Nom et téléphone du client requis.", code="CUSTOMER_REQUIRED")

        # Résoudre ou créer le client pour conserver l'historique client.
        customer = None
        if data.customer_id:
            customer = await self.customers.get(data.customer_id, account_id)
        if customer is None:
            customer = await self.customers.find_by_phone(account_id, customer_phone)
        if customer is None:
            customer = await self.customers.create(
                account_id,
                name=customer_name,
                phone=customer_phone,
            )

        # Préparer les lignes depuis les produits enregistrés.
        lines_doc = []
        total_xof = 0.0
        for entry in data.lines:
            prod = await self.products.get(entry.product_id, account_id, active_only=True)
            if prod is None:
                raise not_found("Produit introuvable ou archivé.")
            unit_price = (
                float(entry.unit_price)
                if entry.unit_price is not None
                else float(prod.get("selling_price") or 0.0)
            )
            line_total = round(unit_price * entry.quantity, 2)
            total_xof += line_total
            lines_doc.append(
                {
                    "product_id": self.db.oid(entry.product_id),
                    "product_name": prod["name"],
                    "sku": prod["sku"],
                    "quantity": entry.quantity,
                    "unit_price": round(unit_price, 2),
                    "total_xof": line_total,
                }
            )
        total_xof = round(total_xof, 2)

        reference = await self.sales.next_reference(account_id)
        sale_doc = {
            "account_id": account_id,
            "user_id": self.db.oid(user_id),
            "reference": reference,
            "customer_id": self.db.oid(customer["id"]),
            "customer_name": customer_name,
            "customer_phone": customer_phone,
            "lines": lines_doc,
            "total_xof": total_xof,
            "status": SaleStatus.COMPLETED.value,
            "notes": data.notes.strip() if data.notes else None,
            "return_reason": None,
            "returned_at": None,
            "created_at": self.db.now(),
        }

        last_error: Optional[Exception] = None
        for attempt in range(_MAX_TX_ATTEMPTS):
            try:
                await self._apply_sale_in_tx(account_id, user_id, sale_doc, customer["id"], customer_name, customer_phone)
                break
            except Exception as exc:
                if not _is_retryable(exc):
                    raise
                last_error = exc
                await asyncio.sleep(0.01 * (attempt + 1))
        else:
            raise last_error  # type: ignore[misc]

        return await self.sales.get(sale_doc["_id"], account_id)  # type: ignore[return-value]

    async def _apply_sale_in_tx(
        self,
        account_id: str,
        user_id: str,
        sale_doc: dict,
        customer_id: str,
        customer_name: str,
        customer_phone: str,
    ) -> None:
        async with await self.db.raw.client.start_session() as session:
            async with session.start_transaction():
                for line in sale_doc["lines"]:
                    pid = str(line["product_id"])
                    qty = int(line["quantity"])
                    updated = await self.db.products.find_one_and_update(
                        {
                            "_id": line["product_id"],
                            "account_id": account_id,
                            "active": True,
                            "quantity": {"$gte": qty},
                        },
                        {"$inc": {"quantity": -qty}, "$set": {"updated_at": self.db.now()}},
                        return_document=ReturnDocument.AFTER,
                        session=session,
                    )
                    if updated is None:
                        cur = await self.products.get(pid, account_id)
                        if cur is None:
                            raise not_found("Produit introuvable.")
                        raise conflict(
                            f"Stock insuffisant pour « {cur['name']} » : disponible {cur['quantity']}, demandé {qty}.",
                            code="INSUFFICIENT_STOCK",
                        )
                    new_qty = int(updated["quantity"])
                    prev_qty = new_qty + qty
                    await self.movements.create(
                        account_id=account_id,
                        product_id=pid,
                        user_id=user_id,
                        type=MovementType.OUT,
                        quantity=qty,
                        previous_quantity=prev_qty,
                        new_quantity=new_qty,
                        reason=f"Vente {sale_doc['reference']} — Client : {customer_name} ({customer_phone})",
                        session=session,
                    )

                await self.customers.record_sale(
                    customer_id,
                    account_id,
                    sale_doc["total_xof"],
                    name=customer_name,
                    session=session,
                )
                await self.sales.create(sale_doc, session=session)

    async def return_sale(
        self,
        account_id: str,
        user_id: str,
        sale_id: str,
        reason: Optional[str] = None,
    ) -> dict:
        sale = await self.sales.get(sale_id, account_id)
        if sale is None:
            raise not_found("Vente introuvable.")
        if sale.get("status") == SaleStatus.RETURNED.value:
            raise conflict("Cette vente a déjà été retournée.", code="SALE_ALREADY_RETURNED")

        last_error: Optional[Exception] = None
        for attempt in range(_MAX_TX_ATTEMPTS):
            try:
                await self._apply_return_in_tx(account_id, user_id, sale, reason)
                break
            except Exception as exc:
                if not _is_retryable(exc):
                    raise
                last_error = exc
                await asyncio.sleep(0.01 * (attempt + 1))
        else:
            raise last_error  # type: ignore[misc]

        return await self.sales.get(sale_id, account_id)  # type: ignore[return-value]

    async def _apply_return_in_tx(
        self,
        account_id: str,
        user_id: str,
        sale: dict,
        reason: Optional[str],
    ) -> None:
        now = self.db.now()
        clean_reason = reason.strip() if reason else "Retour client"
        async with await self.db.raw.client.start_session() as session:
            async with session.start_transaction():
                res = await self.sales.coll.update_one(
                    {
                        "_id": self.db.oid(sale["id"]),
                        "account_id": account_id,
                        "status": SaleStatus.COMPLETED.value,
                    },
                    {
                        "$set": {
                            "status": SaleStatus.RETURNED.value,
                            "returned_at": now,
                            "return_reason": clean_reason,
                        }
                    },
                    session=session,
                )
                if res.matched_count == 0:
                    raise conflict("Cette vente a déjà été retournée.", code="SALE_ALREADY_RETURNED")

                for line in sale.get("lines", []):
                    pid = str(line["product_id"])
                    qty = int(line["quantity"])
                    updated = await self.db.products.find_one_and_update(
                        {"_id": self.db.oid(pid), "account_id": account_id},
                        {"$inc": {"quantity": qty}, "$set": {"updated_at": now}},
                        return_document=ReturnDocument.AFTER,
                        session=session,
                    )
                    if updated is None:
                        raise not_found("Produit introuvable lors du retour.")
                    new_qty = int(updated["quantity"])
                    prev_qty = new_qty - qty
                    await self.movements.create(
                        account_id=account_id,
                        product_id=pid,
                        user_id=user_id,
                        type=MovementType.IN,
                        quantity=qty,
                        previous_quantity=prev_qty,
                        new_quantity=new_qty,
                        reason=f"Retour vente {sale['reference']} — {sale['customer_name']} ({clean_reason})",
                        session=session,
                    )
