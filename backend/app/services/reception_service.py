"""Service réceptions (spec §10, §11, §12) et régularisations de coût.

Règles métier :
1. Une réception est indépendante de l'ordre ET du paiement (cahier §10) :
   elle se crée sur un achat `ordered` / `partially_received`.
2. Validation atomique : mouvements ENTRANTS de stock + réactualisation du
   CMP par produit + écriture dans `cost_history`, le tout dans une seule
   transaction Mongo rejouée en cas de conflit transitoire
   (cf. `movement_service._apply_in_transaction`).
3. Les unités endommagées n'entrent pas en stock vendable : leur coût est
   absorbé par les unités saines (`unit_cost_xof` = (valeur ligne + part de
   dépenses incorporables + frais directs affectés) / unités saines).
4. Les dépenses s'ajustent à la réception déclarée, jamais au contrairement :
   la part d'une ligne = (valeur ligne / valeur total) × total des dépenses
   incorporables, au prorata de la réception réelle.
5. Doublons refusés : la quantité reçue sur une ligne ne peut dépasser le
   reste à recevoir (ordonné − déjà validé sur le dossier, toutes réceptions
   confondues). Le contrôle est refait DANS la transaction de validation.
6. `stock_movements` immuable : aucune correction de mouvement ; les
   ajustements de coût postérieurs passent par les régularisations
   (`cost_history`, kind=`regularization`), sans seconde entrée de stock.
"""

import asyncio
from typing import List, Optional

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import OperationFailure

from app.core.errors import ApiError, conflict, not_found
from app.models.movement import MovementType
from app.models.purchase import PurchaseStatus
from app.models.reception import (
    Reception,
    ReceptionCreate,
    ReceptionLineStatus,
    ReceptionRegularization,
    ReceptionStatus,
)
from app.repositories import (
    Database,
    MovementRepository,
    ProductRepository,
    PurchaseExpenseRepository,
    PurchaseRepository,
    ReceptionRepository,
)

# Nombre maximal de tentatives en cas de conflit d'écriture transitoire
# (cf. `movement_service` / `purchase_service`).
_MAX_TX_ATTEMPTS = 30


def _is_retryable(exc: Exception) -> bool:
    """Un conflit d'écriture transitoire (WriteConflict / code 112) se rejoue."""
    return isinstance(exc, OperationFailure) and (
        exc.code == 112 or exc.has_error_label("TransientTransactionError")
    )


def _round4(value: float) -> float:
    return round(value, 4)


def _pid(value) -> str:
    """Normalise un identifiant produit (ObjectId brut ou str) en str."""
    return "" if value is None else str(value)


class ReceptionService:
    def __init__(self, db: Database):
        self.db = db
        self.receptions = ReceptionRepository(db)
        self.purchases = PurchaseRepository(db)
        self.expenses = PurchaseExpenseRepository(db)
        self.movements = MovementRepository(db)
        self.products = ProductRepository(db)

    # --- Création (optionnellement validée immédiatement) ---------------------
    async def create(
        self,
        account_id: str,
        user_id: str,
        purchase_id: str,
        data: ReceptionCreate,
    ) -> dict:
        purchase = await self._purchase(purchase_id, account_id)
        await self._assert_receivable(purchase)
        doc = await self._prepare_reception(purchase, user_id, data)

        if data.validate_now:
            # Insertion ET validation dans la même transaction (règle 2).
            last_error: Optional[Exception] = None
            for attempt in range(_MAX_TX_ATTEMPTS):
                try:
                    await self._validate_in_transaction(purchase, doc, user_id, insert=True)
                    break
                except Exception as exc:
                    if not _is_retryable(exc):
                        raise
                    last_error = exc
                    await asyncio.sleep(0.01 * (attempt + 1))
            else:
                raise last_error  # type: ignore[misc]
        else:
            await self.receptions.create(doc)
        return await self.get(account_id, doc["_id"])

    # --- Validation différée (réception en attente) ----------------------------
    async def validate(
        self,
        account_id: str,
        user_id: str,
        reception_id: str,
    ) -> dict:
        doc = await self._pending_reception(reception_id, account_id)
        purchase = await self._purchase(doc["purchase_id"], account_id)
        await self._assert_receivable(purchase)
        last_error: Optional[Exception] = None
        for attempt in range(_MAX_TX_ATTEMPTS):
            try:
                await self._validate_in_transaction(purchase, doc, user_id, insert=False)
                break
            except Exception as exc:
                if not _is_retryable(exc):
                    raise
                last_error = exc
                await asyncio.sleep(0.01 * (attempt + 1))
        else:
            raise last_error  # type: ignore[misc]
        return await self.get(account_id, reception_id)

    # --- Annulation (réception en attente uniquement) --------------------------
    async def cancel(self, account_id: str, user_id: str, reception_id: str) -> dict:
        """Annule une réception PENDING : aucun mouvement de stock n'a été produit.

        Une réception VALIDATED est figée (règle 6) : la correction passe par
        une régularisation de coût, jamais par un retour arrière du stock.
        """
        doc = await self._pending_reception(reception_id, account_id)
        result = await self.receptions.coll.update_one(
            {
                "_id": self.db.oid(doc["_id"]),
                "account_id": account_id,
                "status": ReceptionStatus.PENDING.value,
            },
            {"$set": {"status": ReceptionStatus.CANCELLED.value, "cancelled_at": self.db.now()}},
        )
        if result.matched_count == 0:
            raise conflict(
                "Cette réception n'est plus en attente : elle ne peut plus être annulée.",
                code="RECEPTION_ALREADY_VALIDATED",
            )
        return await self.get(account_id, reception_id)

    # --- Préparation (règles 3, 4, 5) ----------------------------------------
    async def _prepare_reception(
        self,
        purchase: dict,
        user_id: str,
        data: ReceptionCreate,
    ) -> dict:
        account_id = purchase["account_id"]
        purchase_lines = await self.purchases.lines(purchase["id"], account_id)
        ordered_by_index = {i: line for i, line in enumerate(purchase_lines)}
        received_by_index = await self._validated_received_by_line(purchase["id"], account_id)

        all_expenses = await self.expenses.list_for_purchase(purchase["id"], account_id)
        # Les frais affectés directement à un produit ne doivent pas être
        # comptés une seconde fois dans le pot commun réparti au prorata de la valeur.
        allocable_total = self._shared_allocable_total(all_expenses)
        direct_totals = self._direct_expense_totals(all_expenses, ordered_by_index)
        ordered_quantity_by_product: dict = {}
        received_quantity_by_product: dict = {}
        for index, line in ordered_by_index.items():
            product_id = _pid(line.get("product_id"))
            ordered_quantity_by_product[product_id] = (
                ordered_quantity_by_product.get(product_id, 0) + int(line.get("quantity", 0))
            )
            received_quantity_by_product[product_id] = (
                received_quantity_by_product.get(product_id, 0) + received_by_index.get(index, 0)
            )

        order_total_xof = float(purchase.get("total_xof") or 0.0)
        lines_doc: List[dict] = []
        seen: set = set()
        for entry in data.lines:
            ordered = ordered_by_index.get(entry.line_index)
            if ordered is None:
                raise ApiError(
                    f"Ligne inconnue : l'index {entry.line_index} n'existe pas dans cet achat.",
                    code="RECEPTION_LINE_INVALID",
                )
            if entry.line_index in seen:
                raise ApiError(
                    f"Ligne dupliquée : l'index {entry.line_index} n'apparaît qu'une fois par réception.",
                    code="RECEPTION_LINE_INVALID",
                )
            seen.add(entry.line_index)

            ordered_qty = int(ordered.get("quantity", 0))
            already = received_by_index.get(entry.line_index, 0)
            remaining = ordered_qty - already
            if entry.received_quantity > remaining:
                raise conflict(
                    f"Ligne {entry.line_index + 1} : {entry.received_quantity} unité(s) reçue(s) "
                    f"pour {remaining} restant(s) à recevoir.",
                    code="RECEPTION_EXCEEDS_REMAINING",
                )

            line_xof = float(ordered.get("total_xof") or 0.0)
            # Règle 4 : la part de dépenses suit la réception réelle déclarée.
            allocable_part = (
                (line_xof / order_total_xof * allocable_total) * (entry.received_quantity / ordered_qty)
                if order_total_xof > 0 and ordered_qty > 0
                else 0.0
            )
            good = entry.received_quantity
            base_value = line_xof / ordered_qty * good if ordered_qty > 0 else 0.0
            product_id = _pid(ordered.get("product_id"))
            product_ordered_qty = ordered_quantity_by_product.get(product_id, 0)
            product_received_before = received_quantity_by_product.get(product_id, 0)
            product_received_after = product_received_before + good
            direct_total = direct_totals.get(product_id, 0.0)
            direct_part = self._direct_expense_share(
                direct_total,
                product_received_before,
                good,
                product_ordered_qty,
            )
            received_quantity_by_product[product_id] = product_received_after
            # Règle 3 : les unités endommagées restent tracées, leur coût est
            # absorbé par les unités saines.
            unit_cost = (
                (base_value + allocable_part + direct_part) / good if good > 0 else 0.0
            )

            lines_doc.append(
                {
                    "line_index": entry.line_index,
                    "product_id": ordered["product_id"],
                    "ordered_quantity": ordered_qty,
                    "received_quantity": good,
                    "missing_quantity": entry.missing_quantity,
                    "damaged_quantity": entry.damaged_quantity,
                    "unit_cost_xof": _round4(unit_cost),
                    "status": self._line_status(entry, ordered_qty),
                    "notes": entry.notes,
                }
            )

        return {
            "account_id": account_id,
            "purchase_id": self.db.oid(purchase["id"]),
            "user_id": self.db.oid(user_id),
            "received_at": data.received_at or self.db.now(),
            "status": ReceptionStatus.PENDING.value,
            "lines": lines_doc,
            "notes": data.notes,
            "created_at": self.db.now(),
        }

    @staticmethod
    def _line_status(entry, ordered_qty: int) -> str:
        if entry.received_quantity == ordered_qty:
            return ReceptionLineStatus.FULL.value
        if entry.missing_quantity > 0:
            return ReceptionLineStatus.SHORT.value
        if entry.received_quantity > 0:
            return ReceptionLineStatus.PARTIAL.value
        return ReceptionLineStatus.OPEN.value

    async def _validated_received_by_line(self, purchase_id: str, account_id: str) -> dict:
        """Quantités validées déjà réceptionnées par ligne (toutes réceptions validées confondues)."""
        receptions = await self.receptions.list_for_purchase(purchase_id, account_id)
        by_index: dict = {}
        for reception in receptions:
            if reception.get("status") != ReceptionStatus.VALIDATED.value:
                continue
            for line in reception.get("lines", []):
                by_index[line["line_index"]] = by_index.get(line["line_index"], 0) + line.get(
                    "received_quantity", 0
                )
        return by_index

    @staticmethod
    def _shared_allocable_total(expenses: List[dict]) -> float:
        """Total des frais incorporables à répartir dans le pot commun.

        Les frais directs (y compris les anciens documents sans méthode mais
        avec product_id) sont exclus : ils sont traités séparément par produit.
        """
        return sum(
            float(expense.get("amount_xof") or 0.0)
            for expense in expenses
            if expense.get("allocable")
            and expense.get("allocation_method") != "direct"
            and not (expense.get("allocation_method") is None and expense.get("product_id"))
        )

    @staticmethod
    def _direct_expense_totals(expenses: List[dict], ordered_by_index: dict) -> dict:
        """Parts de frais DIRECT, par produit du dossier (règle 3)."""
        product_of_index = {
            i: _pid(line.get("product_id")) for i, line in ordered_by_index.items()
        }
        totals: dict = {}
        for expense in expenses:
            if not expense.get("allocable"):
                continue
            method = expense.get("allocation_method")
            target = _pid(expense.get("product_id"))
            if method == "direct":
                # Un frais direct cible un produit ; s'il est hors dossier, il
                # n'affecte aucun produit réceptible ici.
                if target in product_of_index.values():
                    totals[target] = totals.get(target, 0.0) + float(expense.get("amount_xof") or 0.0)
            elif method is None and target:
                # Sans méthode déclarée, le frais s'applique en direct à son
                # produit cible s'il fait partie du dossier ; un même produit
                # peut apparaître sur plusieurs lignes, le frais ne se porte
                # qu'une fois.
                if target in product_of_index.values() and target not in totals:
                    totals[target] = totals.get(target, 0.0) + float(expense.get("amount_xof") or 0.0)
        return totals

    @staticmethod
    def _direct_expense_share(
        total_xof: float,
        previously_received: int,
        received_now: int,
        ordered_total: int,
    ) -> float:
        """Part incrémentale d'un frais direct selon les quantités réceptionnées.

        La différence entre deux cumuls évite de réimputer le frais complet
        à chaque réception et répartit aussi correctement les lignes répétées
        d'un même produit dans un achat.
        """
        if ordered_total <= 0 or received_now <= 0:
            return 0.0
        before = total_xof * previously_received / ordered_total
        after = total_xof * (previously_received + received_now) / ordered_total
        return after - before

    # --- Transaction de validation (règle 2) -----------------------------------
    async def _validate_in_transaction(
        self,
        purchase: dict,
        doc: dict,
        user_id: str,
        *,
        insert: bool,
    ) -> None:
        account_id = doc["account_id"]
        purchase_lines = await self.purchases.lines(purchase["id"], account_id)
        ordered_by_index = {i: line for i, line in enumerate(purchase_lines)}

        async with await self.db.raw.client.start_session() as session:
            async with session.start_transaction():
                if insert:
                    # Cas `validate_now` : la réception n'existe pas encore en base ;
                    # l'insertion est dans la même transaction que les mouvements.
                    await self.receptions.create(doc, session=session)

                # Garde de doublon DANS la transaction : deux validations
                # concurrentes sur la même réception ne peuvent pas se chevaucher.
                result = await self.receptions.coll.update_one(
                    {
                        "_id": self.db.oid(doc["_id"]),
                        "account_id": account_id,
                        "status": ReceptionStatus.PENDING.value,
                    },
                    {"$set": {"status": ReceptionStatus.VALIDATED.value, "validated_at": self.db.now()}},
                    session=session,
                )
                if result.matched_count == 0:
                    current = await self.receptions.get(doc["_id"], account_id)
                    status = current.get("status") if current else None
                    if status == ReceptionStatus.VALIDATED.value:
                        raise conflict(
                            "Cette réception est déjà validée.",
                            code="RECEPTION_ALREADY_VALIDATED",
                        )
                    raise conflict(
                        "Cette réception n'est plus en attente de validation.",
                        code="CONFLICT",
                    )

                # L'achat doit toujours être recevable DANS la transaction
                # (course avec une annulation concurrente).
                cur_purchase = await self.db.purchases.find_one(
                    {"_id": self.db.oid(purchase["id"]), "account_id": account_id}, session=session
                )
                if cur_purchase is None:
                    raise not_found("Achat introuvable.")
                if cur_purchase.get("status") in (
                    PurchaseStatus.CANCELLED.value,
                    PurchaseStatus.RECEIVED.value,
                ):
                    raise conflict(
                        "Un achat annulé ou entièrement réceptionné ne peut plus être validé.",
                        code="PURCHASE_CLOSED",
                    )

                # Règle 5 (refaite ici) : le restant à recevoir est recalculé
                # dans la transaction, toutes autres réceptions validées confondues.
                validated = await self.receptions.coll.find(
                    {
                        "_id": {"$ne": self.db.oid(doc["_id"])},
                        "account_id": account_id,
                        "purchase_id": self.db.oid(purchase["id"]),
                        "status": ReceptionStatus.VALIDATED.value,
                    },
                    session=session,
                ).to_list(length=1000)
                already: dict = {}
                for reception in validated:
                    for line in reception.get("lines", []):
                        already[line["line_index"]] = (
                            already.get(line["line_index"], 0) + line.get("received_quantity", 0)
                        )
                for line in doc["lines"]:
                    ordered_qty = int(ordered_by_index[line["line_index"]].get("quantity", 0))
                    if line["received_quantity"] > ordered_qty - already.get(line["line_index"], 0):
                        raise conflict(
                            "Réception excédant le restant à recevoir : un autre dossier de "
                            "réception est en cours sur cet achat.",
                            code="RECEPTION_EXCEEDS_REMAINING",
                        )

                reference = str(cur_purchase.get("reference") or "")
                for line in doc["lines"]:
                    if line["received_quantity"] <= 0:
                        continue
                    await self._apply_product_receipt(line, doc, reference, account_id, user_id, session)

                # Statut du dossier : complet si tout est reçu (cumulé), sinon partiel.
                ordered_total = sum(int(l.get("quantity", 0)) for l in purchase_lines)
                received_total = sum(already.values()) + sum(
                    int(l.get("received_quantity", 0)) for l in doc["lines"]
                )
                new_status = (
                    PurchaseStatus.RECEIVED.value
                    if received_total >= ordered_total
                    else PurchaseStatus.PARTIALLY_RECEIVED.value
                )
                await self.purchases.set_status(purchase["id"], account_id, new_status, session=session)

    async def _apply_product_receipt(
        self,
        receipt_line: dict,
        reception_doc: dict,
        reference: str,
        account_id: str,
        user_id: str,
        session,
    ) -> None:
        """Entrée de stock + réactualisation du CMP + historique de coût (atome)."""
        product_id = _pid(receipt_line["product_id"])
        good = int(receipt_line["received_quantity"])
        unit_cost = float(receipt_line["unit_cost_xof"] or 0.0)

        # Garde atomique : le produit doit exister pour ce compte.
        product = await self.db.products.find_one(
            {"_id": self.db.oid(product_id), "account_id": account_id}, session=session
        )
        if product is None:
            raise not_found("Réception : produit introuvable.")

        prev_qty = int(product.get("quantity", 0))
        old_cmp = float(product.get("avg_cost") or 0.0)
        new_qty = prev_qty + good
        if new_qty > 0:
            new_cmp = _round4((prev_qty * old_cmp + good * unit_cost) / new_qty)
        else:
            new_cmp = old_cmp

        updated = await self.db.products.find_one_and_update(
            {"_id": self.db.oid(product_id), "account_id": account_id},
            {
                "$inc": {"quantity": good},
                "$set": {
                    "avg_cost": new_cmp,
                    "total_cost": _round4(new_qty * new_cmp),
                    "updated_at": self.db.now(),
                },
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )
        if updated is None:
            raise not_found("Réception : produit introuvable.")

        reason = f"Réception achat {reference}".strip() if reference else "Réception d'achat"
        await self.movements.create(
            account_id=account_id,
            product_id=product_id,
            user_id=user_id,
            type=MovementType.IN,
            quantity=good,
            previous_quantity=prev_qty,
            new_quantity=new_qty,
            reason=reason,
            session=session,
        )
        await self.receptions.add_cost_history(
            account_id=account_id,
            product_id=product_id,
            purchase_id=_pid(reception_doc["purchase_id"]),
            reception_id=_pid(reception_doc["_id"]),
            kind="reception",
            quantity=good,
            unit_cost_xof=unit_cost,
            cmp_before_xof=_round4(old_cmp),
            cmp_after_xof=new_cmp,
            created_by=user_id,
            session=session,
        )

    # --- Régularisation de coût (règle 6, spec §12) -----------------------------
    async def regularize(
        self,
        account_id: str,
        user_id: str,
        reception_id: str,
        data: ReceptionRegularization,
    ) -> dict:
        """Ajuste la valeur du stock (CMP) d'un produit après la validation :
        passage du coût provisoire au réel. Aucune seconde entrée de stock ;
        l'ajustement est tracé dans `cost_history` (kind=`regularization`).
        """
        reception = await self.receptions.get(reception_id, account_id)
        if reception is None:
            raise not_found("Réception introuvable.")
        if reception.get("status") != ReceptionStatus.VALIDATED.value:
            raise conflict(
                "Seule une réception validée peut être régularisée.",
                code="RECEPTION_NOT_VALIDATED",
            )

        product = await self.products.get(data.product_id, account_id, active_only=False)
        if product is None:
            raise not_found("Produit introuvable.")

        async with await self.db.raw.client.start_session() as session:
            async with session.start_transaction():
                cur = await self.db.products.find_one(
                    {"_id": self.db.oid(data.product_id), "account_id": account_id},
                    session=session,
                )
                if cur is None:
                    raise not_found("Produit introuvable.")
                qty = int(cur.get("quantity", 0))
                old_cmp = float(cur.get("avg_cost") or 0.0)
                new_total_cost = _round4(float(cur.get("total_cost") or 0.0) + data.adjustment_xof)
                new_cmp = _round4(new_total_cost / qty) if qty > 0 else old_cmp
                await self.db.products.update_one(
                    {"_id": self.db.oid(data.product_id), "account_id": account_id},
                    {
                        "$set": {
                            "avg_cost": new_cmp,
                            "total_cost": new_total_cost,
                            "updated_at": self.db.now(),
                        }
                    },
                    session=session,
                )
                entry = await self.receptions.add_cost_history(
                    account_id=account_id,
                    product_id=data.product_id,
                    purchase_id=_pid(reception.get("purchase_id")),
                    reception_id=reception_id,
                    kind="regularization",
                    quantity=0,
                    unit_cost_xof=_round4(data.adjustment_xof / qty) if qty > 0 else 0.0,
                    cmp_before_xof=_round4(old_cmp),
                    cmp_after_xof=new_cmp,
                    notes=data.notes,
                    created_by=user_id,
                    session=session,
                )
        return self._cost_history_public(entry)

    # --- Lecture -----------------------------------------------------------------
    async def get(self, account_id: str, reception_id: str) -> dict:
        doc = await self.receptions.get(reception_id, account_id)
        if doc is None:
            raise not_found("Réception introuvable.")
        return self._public(doc)

    async def list_for_purchase(
        self,
        account_id: str,
        purchase_id: str,
    ) -> List[dict]:
        docs = await self.receptions.list_for_purchase(purchase_id, account_id)
        return [self._public(d) for d in docs]

    async def list(
        self,
        account_id: str,
        *,
        purchase_id: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[List[dict], int]:
        docs, total = await self.receptions.list(
            account_id, purchase_id=purchase_id, status=status, page=page, page_size=page_size
        )
        return [self._public(d) for d in docs], total

    async def cost_history(
        self,
        account_id: str,
        product_id: str,
        *,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[List[dict], int]:
        docs, total = await self.receptions.cost_history_for_product(
            product_id, account_id, page=page, page_size=page_size
        )
        return [self._cost_history_public(d) for d in docs], total

    # --- Aides --------------------------------------------------------------------
    async def _purchase(self, purchase_id: str, account_id: str) -> dict:
        doc = await self.purchases.get(purchase_id, account_id)
        if doc is None:
            raise not_found("Achat introuvable.")
        return doc

    async def _assert_receivable(self, purchase: dict) -> None:
        status = purchase.get("status")
        if status in (PurchaseStatus.CANCELLED.value, PurchaseStatus.RECEIVED.value):
            raise conflict(
                "Un achat annulé ou entièrement réceptionné ne peut plus être réceptionné.",
                code="PURCHASE_CLOSED",
            )
        if status == PurchaseStatus.DRAFT.value:
            raise conflict(
                "Un achat en brouillon ne peut pas être réceptionné : passez-le d'abord en commande.",
                code="PURCHASE_NOT_ORDERED",
            )

    async def _pending_reception(self, reception_id: str, account_id: str) -> dict:
        doc = await self.receptions.get(reception_id, account_id)
        if doc is None:
            raise not_found("Réception introuvable.")
        if doc.get("status") != ReceptionStatus.PENDING.value:
            raise conflict(
                "Cette réception n'est plus en attente de validation.",
                code="RECEPTION_ALREADY_VALIDATED",
            )
        return doc

    @staticmethod
    def _public(doc: dict) -> dict:
        data = {k: v for k, v in doc.items() if k != "_id"}
        data["id"] = doc["_id"]
        if isinstance(data.get("purchase_id"), ObjectId):
            data["purchase_id"] = str(data["purchase_id"])
        if isinstance(data.get("user_id"), ObjectId):
            data["user_id"] = str(data["user_id"])
        for line in data.get("lines", []) or []:
            if isinstance(line.get("product_id"), ObjectId):
                line["product_id"] = str(line["product_id"])
        reception = Reception.from_doc(data)
        out = reception.model_dump(mode="json")
        out["id"] = data["id"]
        return out

    @staticmethod
    def _cost_history_public(doc: dict) -> dict:
        data = {k: v for k, v in doc.items() if k != "_id"}
        data["id"] = doc["_id"]
        for key in ("product_id", "purchase_id", "reception_id"):
            if isinstance(data.get(key), ObjectId):
                data[key] = str(data[key])
        return data
