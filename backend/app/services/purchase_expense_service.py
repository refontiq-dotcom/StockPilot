"""Service dépenses d'acquisition (spec §6, §11, §12).

Règles métier :
- Une dépense est rattachée à un achat ; son libellé est libre (catégorie non
  imposée). Elle est « incorporable » (`allocable=True`, rentre dans le CMP)
  ou non (visible, hors CMP).
- Taux figé à l'écriture (devise du compte ou taux explicite) ; l'historique
  n'est jamais recalculé.
- Affectation directe : un produit cible est obligatoire (et doit exister).
- Après une réception validée, plus aucune dépense ne peut être ajoutée ni
  supprimée (le CMP est déjà consolidé) ; seule la modification
  descriptive est autorisée.
"""

from typing import Optional

from app.core.errors import ApiError, conflict, not_found
from app.models.purchase_expense import (
    AllocationMethod,
    PurchaseExpense,
    PurchaseExpenseCreate,
    PurchaseExpenseUpdate,
)
from app.models.purchase import PurchaseStatus
from app.repositories import (
    CurrencyRepository,
    Database,
    ProductRepository,
    PurchaseExpenseRepository,
    PurchaseRepository,
    ReceptionRepository,
)
from app.services._purchase_money import resolve_rate, to_xof


class PurchaseExpenseService:
    def __init__(self, db: Database):
        self.db = db
        self.expenses = PurchaseExpenseRepository(db)
        self.purchases = PurchaseRepository(db)
        self.currencies = CurrencyRepository(db)
        self.products = ProductRepository(db)
        self.receptions = ReceptionRepository(db)

    # --- Création ------------------------------------------------------------
    async def create(self, account_id: str, purchase_id: str, data: PurchaseExpenseCreate) -> dict:
        purchase = await self._purchase(account_id, purchase_id)
        if purchase.get("status") in (PurchaseStatus.CANCELLED.value, PurchaseStatus.RECEIVED.value):
            raise conflict(
                "Cet achat ne peut plus recevoir de dépenses nouvelles (annulé ou entièrement réceptionné).",
                code="PURCHASE_CLOSED",
            )
        await self._ensure_no_validated_reception(purchase_id, account_id)

        doc = await self._prepare_expense_doc(account_id, purchase_id, data)
        await self.expenses.create(doc=doc)
        return await self.get(account_id, doc["_id"])

    async def _prepare_expense_doc(self, account_id: str, purchase_id: str, data: PurchaseExpenseCreate) -> dict:
        await self._check_direct_target(account_id, data.allocation_method, data.product_id)
        currency = data.currency.upper()
        rate = await resolve_rate(self.currencies, account_id, currency, data.rate_to_xof)
        return {
            "account_id": account_id,
            "purchase_id": self.db.oid(purchase_id),
            "label": data.label,
            "category": data.category,
            "amount": data.amount,
            "currency": currency,
            "rate_to_xof": rate,
            "amount_xof": to_xof(data.amount, currency, rate),
            "allocable": data.allocable,
            "allocation_method": data.allocation_method.value if data.allocation_method else None,
            "product_id": self.db.oid(data.product_id) if data.product_id else None,
            "notes": data.notes,
            "created_at": self.db.now(),
        }

    async def _check_direct_target(self, account_id: str, method: Optional[AllocationMethod], product_id: Optional[str]) -> None:
        if method != AllocationMethod.DIRECT:
            return
        if not product_id:
            raise ApiError(
                "Une dépense en affectation directe doit cibler un produit.",
                code="ALLOCATION_DIRECT_WITHOUT_PRODUCT",
            )
        if await self.products.get(product_id, account_id, active_only=False) is None:
            raise not_found("Dépense : produit introuvable pour l'affectation directe.")

    # --- Lecture ---------------------------------------------------------------
    async def get(self, account_id: str, expense_id: str) -> dict:
        doc = await self.expenses.get(expense_id, account_id)
        if doc is None:
            raise not_found("Dépense introuvable.")
        return self._public(doc)

    async def list_for_purchase(self, account_id: str, purchase_id: str) -> list[dict]:
        await self._purchase(account_id, purchase_id)
        return [self._public(d) for d in await self.expenses.list_for_purchase(purchase_id, account_id)]

    # --- Modification ----------------------------------------------------------
    async def update(self, account_id: str, expense_id: str, data: PurchaseExpenseUpdate) -> dict:
        doc = await self.expenses.get(expense_id, account_id)
        if doc is None:
            raise not_found("Dépense introuvable.")
        purchase = await self._purchase(account_id, doc["purchase_id"])
        if purchase.get("status") in (PurchaseStatus.CANCELLED.value, PurchaseStatus.RECEIVED.value):
            raise conflict(
                "Cet achat est clôturé (annulé ou entièrement réceptionné) : dépenses non modifiables.",
                code="PURCHASE_CLOSED",
            )
        await self._ensure_no_validated_reception(doc["purchase_id"], account_id)

        set_doc: dict = {}
        for field in ("label", "category", "notes"):
            value = getattr(data, field)
            if value is not None:
                set_doc[field] = value
        if data.allocable is not None:
            set_doc["allocable"] = data.allocable

        # Affectation directe : cohérence produit / méthode.
        if data.allocation_method is not None or data.product_id is not None:
            method = data.allocation_method or doc.get("allocation_method")
            target = data.product_id or (str(doc["product_id"]) if doc.get("product_id") else None)
            if method == AllocationMethod.DIRECT.value:
                if not target:
                    raise ApiError(
                        "Une dépense en affectation directe doit cibler un produit.",
                        code="ALLOCATION_DIRECT_WITHOUT_PRODUCT",
                    )
                if await self.products.get(target, account_id, active_only=False) is None:
                    raise not_found("Dépense : produit introuvable pour l'affectation directe.")
            set_doc["allocation_method"] = method
            set_doc["product_id"] = self.db.oid(target) if target else None

        updated = await self.expenses.update(expense_id, account_id, set_doc)
        if updated is None:
            raise not_found("Dépense introuvable.")
        return self._public(updated)

    # --- Suppression -----------------------------------------------------------
    async def delete(self, account_id: str, expense_id: str) -> None:
        doc = await self.expenses.get(expense_id, account_id)
        if doc is None:
            raise not_found("Dépense introuvable.")
        purchase = await self._purchase(account_id, doc["purchase_id"])
        if purchase.get("status") in (PurchaseStatus.CANCELLED.value, PurchaseStatus.RECEIVED.value):
            raise conflict(
                "Cet achat est clôturé (annulé ou entièrement réceptionné) : dépenses non supprimables.",
                code="PURCHASE_CLOSED",
            )
        await self._ensure_no_validated_reception(doc["purchase_id"], account_id)
        await self.expenses.delete(expense_id, account_id)

    # --- Aides ------------------------------------------------------------------
    async def _purchase(self, account_id: str, purchase_id: str) -> dict:
        doc = await self.purchases.get(purchase_id, account_id)
        if doc is None:
            raise not_found("Achat introuvable.")
        return doc

    async def _ensure_no_validated_reception(self, purchase_id: str, account_id: str) -> None:
        """Après une réception validée, le CMP est consolidé : verrouillage des dépenses."""
        for reception in await self.receptions.list_for_purchase(purchase_id, account_id):
            if reception.get("status") == "validated":
                raise conflict(
                    "Une réception est déjà validée pour cet achat : les dépenses sont figées "
                    "dans le coût d'acquisition (correction par régularisation).",
                    code="RECEPTION_VALIDATED",
                )

    @staticmethod
    def _public(doc: dict) -> dict:
        data = {k: v for k, v in doc.items() if k != "_id"}
        expense = PurchaseExpense.from_doc(data)
        out = expense.model_dump(mode="json")
        out["id"] = str(doc["_id"])
        return out
