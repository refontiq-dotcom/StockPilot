"""Service paiements (spec §9).

Règles métier :
- Append-only : un paiement n'est jamais modifié ni supprimé (correction par
  mouvement inverse, hors périmètre v1) ; il ne crée JAMAIS de mouvement de
  stock.
- Paiements distincts fournisseur / transitaire (`payee_kind`) ; le payeur
  doit être celui de l'achat (règle de cohérence).
- Taux figé à l'écriture (devise du dossier ou XOF).
- Un paiement qui ferait dépasser le dû du dossier est rejeté (409
  `PAYMENT_EXCEEDS_DUE`) ; le solde est toujours calculé en XOF.
- Un achat annulé n'accepte plus de paiement.
"""

from typing import Optional

from app.core.errors import ApiError, conflict, not_found
from app.models.money import VALUATION_CURRENCY
from app.models.purchase import PurchaseStatus
from app.models.purchase_payment import (
    PayeeKind,
    PurchasePayment,
    PurchasePaymentCreate,
)
from app.repositories import (
    CarrierRepository,
    CurrencyRepository,
    Database,
    PurchasePaymentRepository,
    PurchaseRepository,
    SupplierRepository,
)
from app.services._purchase_money import resolve_rate, to_xof

# Tolérance de flottant sur le contrôle du dû (comparaison de décimaux).
_DUE_TOLERANCE = 1e-6


class PurchasePaymentService:
    def __init__(self, db: Database):
        self.db = db
        self.payments = PurchasePaymentRepository(db)
        self.purchases = PurchaseRepository(db)
        self.currencies = CurrencyRepository(db)
        self.suppliers = SupplierRepository(db)
        self.carriers = CarrierRepository(db)

    # --- Création ------------------------------------------------------------
    async def create(self, account_id: str, purchase_id: str, user_id: str, data: PurchasePaymentCreate) -> dict:
        purchase = await self._purchase(account_id, purchase_id)
        if purchase.get("status") == PurchaseStatus.CANCELLED.value:
            raise conflict("Un achat annulé ne peut plus être payé.", code="PURCHASE_CANCELLED")

        await self._check_payee(account_id, purchase, data.payee_kind, data.payee_id)

        currency = data.currency.upper()
        rate = await resolve_rate(self.currencies, account_id, currency, data.rate_to_xof)
        amount_xof = to_xof(data.amount, currency, rate)

        # Contrôle du dû (tous paiements du dossier, fournisseur ET transitaire).
        paid_xof = await self.payments.total_paid_xof(purchase_id, account_id)
        due_xof = purchase.get("total_xof", 0.0) - paid_xof
        if amount_xof > due_xof + _DUE_TOLERANCE:
            raise conflict(
                f"Paiement supérieur au dû de l'achat (dû : {due_xof:,.0f} XOF, "
                f"paiement : {amount_xof:,.0f} XOF). Les crédits ne sont pas pris en charge (v1).",
                code="PAYMENT_EXCEEDS_DUE",
            )

        doc = {
            "account_id": account_id,
            "purchase_id": self.db.oid(purchase_id),
            "payee_kind": data.payee_kind.value,
            "payee_id": self.db.oid(data.payee_id),
            "amount": data.amount,
            "currency": currency,
            "rate_to_xof": rate,
            "amount_xof": amount_xof,
            "method": data.method.value,
            "paid_at": data.paid_at or self.db.now(),
            "notes": data.notes,
            "created_at": self.db.now(),
            "created_by": self.db.oid(user_id),
        }
        await self.payments.create(doc)
        return await self.get(account_id, doc["_id"])

    async def _check_payee(self, account_id: str, purchase: dict, payee_kind: PayeeKind, payee_id: str) -> None:
        """Le payeur d'un achat est figé : fournisseur du dossier, ou transitaire s'il en a un."""
        if payee_kind == PayeeKind.SUPPLIER:
            supplier = await self.suppliers.get(payee_id, account_id, active_only=False)
            if supplier is None:
                raise not_found("Fournisseur introuvable.")
            if str(purchase.get("supplier_id")) != payee_id:
                raise ApiError(
                    "Ce paiement doit être adressé au fournisseur de l'achat.",
                    code="PAYEE_MISMATCH",
                )
        else:
            carrier = await self.carriers.get(payee_id, account_id, active_only=False)
            if carrier is None:
                raise not_found("Transitaire introuvable.")
            if str(purchase.get("carrier_id") or "") != payee_id:
                raise ApiError(
                    "Cet achat n'a pas de transitaire : paiement au transitaire impossible.",
                    code="PAYEE_MISMATCH",
                )

    # --- Lecture ---------------------------------------------------------------
    async def get(self, account_id: str, payment_id: str) -> dict:
        doc = await self.payments.get(payment_id, account_id)
        if doc is None:
            raise not_found("Paiement introuvable.")
        return self._public(doc)

    async def list_for_purchase(self, account_id: str, purchase_id: str, *, payee_kind: Optional[str] = None) -> list[dict]:
        await self._purchase(account_id, purchase_id)
        docs = await self.payments.list_for_purchase(purchase_id, account_id)
        if payee_kind:
            docs = [d for d in docs if d.get("payee_kind") == payee_kind]
        return [self._public(d) for d in docs]

    # --- Aides ------------------------------------------------------------------
    async def _purchase(self, account_id: str, purchase_id: str) -> dict:
        doc = await self.purchases.get(purchase_id, account_id)
        if doc is None:
            raise not_found("Achat introuvable.")
        return doc

    @staticmethod
    def _public(doc: dict) -> dict:
        data = {k: v for k, v in doc.items() if k != "_id"}
        payment = PurchasePayment.from_doc(data)
        out = payment.model_dump(mode="json")
        out["id"] = str(doc["_id"])
        return out
