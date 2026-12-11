"""Service achats (spec §5, §7, §8).

Règles métier (module Achats & coûts d'acquisition) :
1. Un achat est un bon de commande multi-produits : sa création n'augmente PAS
   le stock (seule la réception le fait, via le mécanisme de mouvements).
2. Multi-devises : le taux est figé à l'écriture (devise du compte ou taux
   explicite) ; l'historique n'est jamais recalculé.
3. Les lignes et totaux sont calculés côté serveur, jamais transmis par le
   client (seuls `total`/`total_xof` sont dérivés).
4. Achats + dépenses de création sont insérés de façon atomique (transaction
   Mongo, rejouée en cas de conflit transitoire — cf. `movement_service`).
5. Isolation inter-comptes (bornée dans les repositories).
"""

import asyncio
from typing import List, Optional

from pymongo.errors import OperationFailure

from app.core.errors import ApiError, conflict, not_found
from app.models.money import VALUATION_CURRENCY
from app.models.purchase import (
    PaymentStatus,
    Purchase,
    PurchaseCreate,
    PurchaseStatus,
    PurchaseUpdate,
)
from app.models.purchase_expense import AllocationMethod, PurchaseExpenseCreate
from app.repositories import (
    CarrierRepository,
    CurrencyRepository,
    Database,
    ProductRepository,
    PurchaseExpenseRepository,
    PurchasePaymentRepository,
    PurchaseRepository,
    ReceptionRepository,
    SupplierRepository,
)
from app.services._purchase_money import resolve_rate, to_xof

# Nombre maximal de tentatives en cas de conflit d'écriture transitoire
# (cf. `movement_service._apply_in_transaction`).
_MAX_TX_ATTEMPTS = 30


def _is_retryable(exc: Exception) -> bool:
    """Un conflit d'écriture transitoire (WriteConflict / code 112) se rejoue."""
    return isinstance(exc, OperationFailure) and (
        exc.code == 112 or exc.has_error_label("TransientTransactionError")
    )


class PurchaseService:
    def __init__(self, db: Database):
        self.db = db
        self.purchases = PurchaseRepository(db)
        self.expenses = PurchaseExpenseRepository(db)
        self.payments = PurchasePaymentRepository(db)
        self.currencies = CurrencyRepository(db)
        self.suppliers = SupplierRepository(db)
        self.carriers = CarrierRepository(db)
        self.products = ProductRepository(db)

    # --- Création ------------------------------------------------------------
    async def create(self, account_id: str, user_id: str, data: PurchaseCreate) -> dict:
        """Crée le dossier d'achat (+ dépenses éventuelles) en statut `ordered`.

        Aucune augmentation de stock n'est produite (règle 1).
        """
        # 404 rapides hors transaction.
        supplier = await self.suppliers.get(data.supplier_id, account_id, active_only=False)
        if supplier is None:
            raise not_found("Fournisseur introuvable.")
        if data.carrier_id:
            carrier = await self.carriers.get(data.carrier_id, account_id, active_only=False)
            if carrier is None:
                raise not_found("Transitaire introuvable.")
        for line in data.lines:
            if await self.products.get(line.product_id, account_id, active_only=False) is None:
                raise not_found("Ligne de commande : produit introuvable.")

        currency = data.currency.upper()
        rate = await resolve_rate(self.currencies, account_id, currency, data.rate_to_xof)
        lines_doc = self._compute_lines(data, currency, rate)
        expense_docs = await self._prepare_expenses(account_id, data.expenses or [])

        doc = {
            "account_id": account_id,
            "user_id": self.db.oid(user_id),
            "reference": await self.purchases.next_reference(account_id),
            "type": data.type.value,
            "supplier_id": self.db.oid(data.supplier_id),
            "carrier_id": self.db.oid(data.carrier_id) if data.carrier_id else None,
            "order_date": data.order_date,
            "expected_date": data.expected_date,
            "currency": currency,
            "rate_to_xof": rate,
            "invoice_ref": data.invoice_ref,
            "notes": data.notes,
            "lines": lines_doc["lines"],
            "total": lines_doc["total"],
            "total_xof": lines_doc["total_xof"],
            "status": PurchaseStatus.ORDERED.value,
            "created_at": self.db.now(),
        }

        if not expense_docs:
            # Pas de dépenses : simple insertion (la transaction ne sert à rien ici).
            await self.purchases.create(doc)
            return await self.get(account_id, doc["_id"])

        # Achats + dépenses insérés de façon atomique (règle 4).
        last_error: Optional[Exception] = None
        for attempt in range(_MAX_TX_ATTEMPTS):
            try:
                await self._create_with_expenses_in_transaction(doc, expense_docs)
                break
            except Exception as exc:
                if not _is_retryable(exc):
                    raise
                last_error = exc
                await asyncio.sleep(0.01 * (attempt + 1))
        else:
            raise last_error  # type: ignore[misc]
        return await self.get(account_id, doc["_id"])

    async def _create_with_expenses_in_transaction(self, doc: dict, expense_docs: List[dict]) -> None:
        async with await self.db.raw.client.start_session() as session:
            async with session.start_transaction():
                await self.purchases.create(doc, session=session)
                purchase_oid = doc["_id"]
                for exp in expense_docs:
                    exp_doc = dict(exp)
                    exp_doc["purchase_id"] = self.db.oid(purchase_oid)
                    await self.expenses.create(doc=exp_doc, session=session)

    # --- Taux & totaux ---------------------------------------------------------
    def _compute_lines(self, data: PurchaseCreate, currency: str, rate: Optional[float]) -> dict:
        """Calcule total / total_xof de chaque ligne et du dossier (côté serveur)."""
        lines = []
        total = 0.0
        total_xof = 0.0
        for line in data.lines:
            gross = round(line.quantity * line.unit_price, 4)
            if line.discount > gross:
                raise ApiError(
                    "La remise dépasse le montant de la ligne de commande.",
                    code="DISCOUNT_EXCEEDS_LINE",
                )
            line_total = round(gross - line.discount, 4)
            line_xof = to_xof(line_total, currency, rate)
            lines.append(
                {
                    "product_id": self.db.oid(line.product_id),
                    "quantity": line.quantity,
                    "unit_price": line.unit_price,
                    "discount": line.discount,
                    "total": line_total,
                    "total_xof": line_xof,
                }
            )
            total += line_total
            total_xof += line_xof
        return {"lines": lines, "total": round(total, 4), "total_xof": round(total_xof, 4)}

    async def _prepare_expenses(self, account_id: str, expenses: List[PurchaseExpenseCreate]) -> List[dict]:
        """Valide et prépare les dépenses de création (taux figé, règles §6)."""
        docs: List[dict] = []
        for exp in expenses:
            if exp.allocation_method == AllocationMethod.DIRECT:
                if not exp.product_id:
                    raise ApiError(
                        "Une dépense en affectation directe doit cibler un produit.",
                        code="ALLOCATION_DIRECT_WITHOUT_PRODUCT",
                    )
                if await self.products.get(exp.product_id, account_id, active_only=False) is None:
                    raise not_found("Dépense : produit introuvable pour l'affectation directe.")
            currency = exp.currency.upper()
            rate = await resolve_rate(self.currencies, account_id, currency, exp.rate_to_xof)
            amount_xof = to_xof(exp.amount, currency, rate)
            docs.append(
                {
                    "account_id": account_id,
                    "label": exp.label,
                    "category": exp.category,
                    "amount": exp.amount,
                    "currency": currency,
                    "rate_to_xof": rate,
                    "amount_xof": amount_xof,
                    "allocable": exp.allocable,
                    "allocation_method": exp.allocation_method.value if exp.allocation_method else None,
                    "product_id": self.db.oid(exp.product_id) if exp.product_id else None,
                    "notes": exp.notes,
                    "created_at": self.db.now(),
                }
            )
        return docs

    # --- Lecture ---------------------------------------------------------------
    async def get(self, account_id: str, purchase_id: str) -> dict:
        doc = await self.purchases.get(purchase_id, account_id)
        if doc is None:
            raise not_found("Achat introuvable.")
        return await self._with_computed(doc, account_id)

    async def list(
        self,
        account_id: str,
        *,
        status: Optional[str] = None,
        type: Optional[str] = None,
        supplier_id: Optional[str] = None,
        currency: Optional[str] = None,
        from_date=None,
        to_date=None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[List[dict], int]:
        docs, total = await self.purchases.list(
            account_id,
            status=status,
            type=type,
            supplier_id=supplier_id,
            currency=currency,
            from_date=from_date,
            to_date=to_date,
            page=page,
            page_size=page_size,
        )
        return [self._public(d) for d in docs], total

    async def _with_computed(self, doc: dict, account_id: str) -> dict:
        """Détail : ajout des champs calculés (jamais stockés)."""
        public = self._public(doc)
        purchase_id = public["id"]
        public["expenses_total_xof"] = await self.expenses.allocable_total_xof(purchase_id, account_id)
        public["paid_xof"] = await self.payments.total_paid_xof(purchase_id, account_id)
        public["due_xof"] = max(0.0, public["total_xof"] - public["paid_xof"])
        public["payment_status"] = await self._payment_status(public)
        return public

    async def _payment_status(self, public: dict) -> str:
        paid = public["paid_xof"]
        total = public["total_xof"]
        if total > 0 and paid >= total - 1e-6:
            return PaymentStatus.PAID.value
        if paid > 0:
            return PaymentStatus.PARTIALLY_PAID.value
        return PaymentStatus.UNPAID.value

    # --- Modification descriptive (lignes figées à `ordered`) ----------------
    async def update(self, account_id: str, purchase_id: str, data: PurchaseUpdate) -> dict:
        doc = await self.purchases.get(purchase_id, account_id)
        if doc is None:
            raise not_found("Achat introuvable.")
        if doc.get("status") == PurchaseStatus.CANCELLED.value:
            raise conflict("Un achat annulé ne peut plus être modifié.", code="PURCHASE_CANCELLED")

        set_doc: dict = {}
        if data.type is not None:
            set_doc["type"] = data.type.value
        if data.order_date is not None:
            set_doc["order_date"] = data.order_date
        if data.expected_date is not None:
            set_doc["expected_date"] = data.expected_date
        if data.invoice_ref is not None:
            set_doc["invoice_ref"] = data.invoice_ref
        if data.notes is not None:
            set_doc["notes"] = data.notes

        # Changement de devise / taux : on refige la valorisation du dossier
        # (les lignes d'origine restent les mêmes ; seuls les équivalents XOF bougent).
        if data.currency is not None or data.rate_to_xof is not None:
            currency = (data.currency or doc.get("currency", VALUATION_CURRENCY)).upper()
            new_rate = await resolve_rate(self.currencies, account_id, currency, data.rate_to_xof)
            lines = doc.get("lines", [])
            total = 0.0
            total_xof = 0.0
            for line in lines:
                line_total = round(line.get("total", 0.0), 4)
                line["total_xof"] = to_xof(line_total, currency, new_rate)
                total += line_total
                total_xof += line["total_xof"]
            set_doc.update(
                {
                    "currency": currency,
                    "rate_to_xof": new_rate,
                    "lines": lines,
                    "total": round(total, 4),
                    "total_xof": round(total_xof, 4),
                }
            )

        updated = await self.purchases.update(purchase_id, account_id, set_doc)
        if updated is None:
            raise not_found("Achat introuvable.")
        return await self._with_computed(updated, account_id)

    # --- Annulation ------------------------------------------------------------
    async def cancel(self, account_id: str, purchase_id: str) -> dict:
        doc = await self.purchases.get(purchase_id, account_id)
        if doc is None:
            raise not_found("Achat introuvable.")
        if doc.get("status") == PurchaseStatus.CANCELLED.value:
            raise conflict("Cet achat est déjà annulé.", code="PURCHASE_CANCELLED")
        if doc.get("status") == PurchaseStatus.RECEIVED.value:
            raise conflict(
                "Un achat entièrement réceptionné ne peut pas être annulé.",
                code="PURCHASE_RECEIVED",
            )
        # Une réception validée a déjà produit des mouvements de stock et du CMP :
        # l'annulation est alors interdite (le stock entrant serait orphelin).
        receptions = ReceptionRepository(self.db)
        for reception in await receptions.list_for_purchase(purchase_id, account_id):
            if reception.get("status") == "validated":
                raise conflict(
                    "Cet achat a déjà une réception validée : annulation impossible.",
                    code="RECEPTION_EXISTS",
                )
        updated = await self.purchases.set_status(purchase_id, account_id, PurchaseStatus.CANCELLED.value)
        return await self._with_computed(updated, account_id)

    # --- Sérialisation ----------------------------------------------------------
    @staticmethod
    def _public(doc: dict) -> dict:
        data = {k: v for k, v in doc.items() if k != "_id"}
        data["id"] = doc["_id"]
        for key in ("supplier_id", "carrier_id", "user_id"):
            if data.get(key):
                data[key] = str(data[key])
        for line in data.get("lines", []) or []:
            if line.get("product_id"):
                line["product_id"] = str(line["product_id"])
        purchase = Purchase.from_doc(data)
        out = purchase.model_dump(mode="json")
        out["id"] = data["id"]
        return out
