"""Tests d'intégration Phase C : achats & coûts d'acquisition (spec §5, §6, §7, §8, §9, §10, §11, §12).

Teste le flux complet : fournisseur → achat → paiement → réception.
"""

import asyncio
from datetime import datetime, timedelta
from typing import AsyncGenerator
from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.security import create_access_token
from app.models.carrier import CarrierCreate
from app.models.money import VALUATION_CURRENCY
from app.models.purchase import (
    PurchaseCreate,
    PurchaseType,
    PurchaseStatus,
)
from bson import ObjectId
from app.models.purchase_expense import PurchaseExpenseCreate, AllocationMethod
from app.models.purchase_payment import PayeeKind, PaymentMethod, PurchasePaymentCreate
from app.models.supplier import SupplierCreate
from app.repositories import Database


# ============================================================================
# Fixtures supplémentaires pour Phase C (repositories & services)
# ============================================================================

@pytest_asyncio.fixture
async def supplier_repo(database: Database):
    from app.repositories import SupplierRepository
    return SupplierRepository(database)


@pytest_asyncio.fixture
async def carrier_repo(database: Database):
    from app.repositories import CarrierRepository
    return CarrierRepository(database)


@pytest_asyncio.fixture
async def purchase_repo(database: Database):
    from app.repositories import PurchaseRepository
    return PurchaseRepository(database)


@pytest_asyncio.fixture
async def expense_repo(database: Database):
    from app.repositories import PurchaseExpenseRepository
    return PurchaseExpenseRepository(database)


@pytest_asyncio.fixture
async def payment_repo(database: Database):
    from app.repositories import PurchasePaymentRepository
    return PurchasePaymentRepository(database)


@pytest_asyncio.fixture
async def supplier_service(database: Database):
    from app.services.supplier_service import SupplierService
    return SupplierService(database)


@pytest_asyncio.fixture
async def carrier_service(database: Database):
    from app.services.carrier_service import CarrierService
    return CarrierService(database)


@pytest_asyncio.fixture
async def purchase_service(database: Database):
    from app.services.purchase_service import PurchaseService
    return PurchaseService(database)


@pytest_asyncio.fixture
async def expense_service(database: Database):
    from app.services.purchase_expense_service import PurchaseExpenseService
    return PurchaseExpenseService(database)


@pytest_asyncio.fixture
async def payment_service(database: Database):
    from app.services.purchase_payment_service import PurchasePaymentService
    return PurchasePaymentService(database)


@pytest_asyncio.fixture
async def test_supplier(supplier_repo, test_account: SimpleNamespace) -> SimpleNamespace:
    """Fournisseur de test."""
    sup_dict = await supplier_repo.create(
        test_account.id,
        name="Fournisseur Test ABC",
        phone="+221 77 123 4567",
        email="contact@abc.com",
        address="123 Rue du Commerce, Dakar",
    )
    return SimpleNamespace(id=sup_dict["_id"], **sup_dict)


@pytest_asyncio.fixture
async def test_carrier(carrier_repo, test_account: SimpleNamespace) -> SimpleNamespace:
    """Transitaire de test."""
    car_dict = await carrier_repo.create(
        test_account.id,
        name="Transitaire Express",
        phone="+221 33 987 6543",
        email="info@express.tn",
    )
    return SimpleNamespace(id=car_dict["_id"], **car_dict)


@pytest_asyncio.fixture
async def test_category(category_repo, test_account: SimpleNamespace) -> SimpleNamespace:
    """Catégorie de test."""
    cat_dict = await category_repo.create(test_account.id, "Épicerie")
    return SimpleNamespace(id=cat_dict["_id"], **cat_dict)


@pytest_asyncio.fixture
async def test_product(product_repo, test_account: SimpleNamespace, test_category: SimpleNamespace):
    """Produit de test."""
    prod_dict = await product_repo.create(
        test_account.id,
        name="Produit Test",
        sku="TEST-001",
        category_id=test_category.id,
        purchase_price=10.00,
        selling_price=25.00,
        quantity=100,
        minimum_quantity=10,
    )
    return SimpleNamespace(id=prod_dict["_id"], **prod_dict)


# ============================================================================
# Client HTTP pour tests Phase C
# ============================================================================

@pytest_asyncio.fixture
async def async_client_phase_c(database: Database) -> AsyncGenerator[AsyncClient, None]:
    """Client HTTP pour tests Phase C."""
    from app.main import app
    app.state.db = database
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


# ============================================================================
# Tests : Création et liste des fournisseurs
# ============================================================================

class TestSupplierCreation:
    """Tests de création de fournisseurs (spec §3)."""

    async def test_create_supplier_success(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
    ):
        """Création réussie d'un fournisseur."""
        payload = {
            "name": "Nouveau Fournisseur",
            "phone": "+221 77 111 2222",
            "email": "nouveau@fsr.com",
            "address": "Avenue Président, Dakar",
        }
        response = await async_client_phase_c.post(
            "/api/suppliers",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Nouveau Fournisseur"
        assert data["phone"] == "+221 77 111 2222"
        assert data["email"] == "nouveau@fsr.com"
        assert data["account_id"] == str(test_account.id)
        assert data["active"] is True

    async def test_create_supplier_requires_admin(self, async_client_phase_c, auth_headers_user):
        """Création de fournisseur par un utilisateur non-admin → 403 Forbidden."""
        payload = {
            "name": "Fournisseur Non Admin",
            "phone": "+221 77 333 4444",
        }
        response = await async_client_phase_c.post(
            "/api/suppliers",
            headers=auth_headers_user,
            json=payload,
        )
        assert response.status_code == 403

    async def test_list_suppliers(self, async_client_phase_c, auth_headers, test_supplier: SimpleNamespace):
        """Liste des fournisseurs du compte."""
        response = await async_client_phase_c.get(
            "/api/suppliers",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert data["total"] >= 1  # Au moins le fournisseur de test


# ============================================================================
# Tests : Création et liste des transitaires
# ============================================================================

class TestCarrierCreation:
    """Tests de création de transitaires (spec §4)."""

    async def test_create_carrier_success(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
    ):
        """Création réussie d'un transitaire."""
        payload = {
            "name": "Nouveau Transitaire",
            "phone": "+221 33 555 6666",
            "email": "contact@trans.fr",
        }
        response = await async_client_phase_c.post(
            "/api/carriers",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Nouveau Transitaire"
        assert data["phone"] == "+221 33 555 6666"
        assert data["account_id"] == str(test_account.id)

    async def test_create_carrier_duplicate_returns_409(
        self,
        async_client_phase_c,
        auth_headers,
    ):
        """Création d'un transitaire avec un nom déjà existant → 409 CARRIER_EXISTS."""
        payload = {"name": "Transitaire Doublon", "phone": "+221 33 555 0000"}
        first = await async_client_phase_c.post("/api/carriers", headers=auth_headers, json=payload)
        assert first.status_code == 201

        second = await async_client_phase_c.post("/api/carriers", headers=auth_headers, json=payload)
        assert second.status_code == 409
        assert second.json()["code"] == "CARRIER_EXISTS"

    async def test_create_carrier_requires_admin(self, async_client_phase_c, auth_headers_user):
        """Création de transitaire par un utilisateur non-admin → 403."""
        payload = {
            "name": "Transitaire Non Admin",
            "phone": "+221 33 777 8888",
        }
        response = await async_client_phase_c.post(
            "/api/carriers",
            headers=auth_headers_user,
            json=payload,
        )
        assert response.status_code == 403

    async def test_list_carriers(self, async_client_phase_c, auth_headers, test_carrier: SimpleNamespace):
        """Liste des transitaires du compte."""
        response = await async_client_phase_c.get(
            "/api/carriers",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert data["total"] >= 1


# ============================================================================
# Tests : Création et gestion des achats
# ============================================================================

class TestPurchaseCreation:
    """Tests de création d'achats (spec §5, §7, §8)."""

    async def test_create_purchase_success(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
    ):
        """Création réussie d'un achat."""
        future_date = datetime.now() + timedelta(days=14)
        payload = {
            "type": PurchaseType.LOCAL.value,
            "supplier_id": str(test_supplier.id),
            "order_date": datetime.now().isoformat(),
            "expected_date": future_date.isoformat(),
            "currency": VALUATION_CURRENCY,
            "invoice_ref": "FAC-TEST-001",
            "notes": "Test création achat",
            "lines": [{
                "product_id": str(test_product.id),
                "quantity": 5,
                "unit_price": 15.00,
                "discount": 0.00,
            }],
        }
        response = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["reference"].startswith("ACH-")
        assert data["type"] == PurchaseType.LOCAL.value
        assert data["supplier_id"] == str(test_supplier.id)
        assert data["status"] == PurchaseStatus.ORDERED.value
        assert data["total"] == 75.00  # 5 * 15
        assert "account_id" in data

    async def test_create_purchase_with_carrier(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_carrier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
    ):
        """Création d'un achat avec transitaire (spec §7 - transit)."""
        payload = {
            "type": PurchaseType.INTERNATIONAL.value,
            "supplier_id": str(test_supplier.id),
            "carrier_id": str(test_carrier.id),
            "order_date": datetime.now().isoformat(),
            "currency": VALUATION_CURRENCY,
            "lines": [{
                "product_id": str(test_product.id),
                "quantity": 10,
                "unit_price": 20.00,
                "discount": 0.00,
            }],
        }
        response = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["carrier_id"] == str(test_carrier.id)
        assert data["type"] == PurchaseType.INTERNATIONAL.value

    async def test_create_purchase_requires_supplier(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
    ):
        """Création d'achat sans fournisseur → 422 (validation Pydantic)."""
        payload = {
            "type": PurchaseType.LOCAL.value,
            "order_date": datetime.now().isoformat(),
            "lines": [{
                "product_id": str(test_product.id),
                "quantity": 5,
                "unit_price": 10.00,
                "discount": 0.00,
            }],
        }
        response = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 422  # Pydantic validation error

    async def test_create_purchase_require_admin(self, async_client_phase_c, auth_headers_user):
        """Création d'achat par utilisateur non-admin → 403."""
        payload = {
            "type": PurchaseType.LOCAL.value,
            "supplier_id": "some-id",
            "order_date": datetime.now().isoformat(),
            "lines": [{
                "product_id": "some-product-id",
                "quantity": 1,
                "unit_price": 10.00,
                "discount": 0.00,
            }],
        }
        response = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers_user,
            json=payload,
        )
        assert response.status_code == 403

    async def test_create_purchase_invalid_supplier(self, async_client_phase_c, auth_headers):
        """Création d'achat avec fournisseur invalide → 404."""
        payload = {
            "type": PurchaseType.LOCAL.value,
            "supplier_id": "000000000000000000000000",  # ID inexistant
            "order_date": datetime.now().isoformat(),
            "lines": [{
                "product_id": "000000000000000000000001",
                "quantity": 5,
                "unit_price": 10.00,
                "discount": 0.00,
            }],
        }
        response = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 404

    async def test_create_purchase_lines_must_have_products(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
    ):
        """Création d'achat avec ligne produit invalide → 404."""
        payload = {
            "type": PurchaseType.LOCAL.value,
            "supplier_id": str(test_supplier.id),
            "order_date": datetime.now().isoformat(),
            "lines": [{
                "product_id": "000000000000000000000001",  # Produit inexistant
                "quantity": 5,
                "unit_price": 10.00,
                "discount": 0.00,
            }],
        }
        response = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 404

    async def test_create_purchase_total_calculated_server_side(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
    ):
        """Le total des lignes est calculé côté serveur, non transmis par le client."""
        payload = {
            "type": PurchaseType.LOCAL.value,
            "supplier_id": str(test_supplier.id),
            "order_date": datetime.now().isoformat(),
            "lines": [
                {
                    "product_id": str(test_product.id),
                    "quantity": 5,
                    "unit_price": 10.00,
                    "discount": 2.00,  # Remise
                },
                {
                    "product_id": str(test_product.id),
                    "quantity": 3,
                    "unit_price": 10.00,
                    "discount": 0.00,
                },
            ],
        }
        response = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 201
        data = response.json()
        # Le client n'a pas envoyé de `total` ou `total_xof` - le serveur les calcule
        assert "total" in data
        assert "total_xof" in data
        # 5*10 + 3*10 = 80, mais avec remise: 5*10 - 2 = 48, + 3*10 = 78
        assert abs(data["total"] - 78.0) < 0.01


# ============================================================================
# Tests : Paiements aux fournisseurs
# ============================================================================

class TestPurchasePayment:
    """Tests de paiement aux fournisseurs (spec §9)."""

    async def test_create_supplier_payment(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
        purchase_repo,
    ):
        """Paiement à un fournisseur."""
        # Créer d'abord un achat
        purchase = await purchase_repo.create({
            "account_id": test_account.id,
            "user_id": test_account.id,  # user_id fictif
            "reference": "ACH-2026-0002",
            "type": PurchaseType.LOCAL.value,
            "supplier_id": test_supplier.id,
            "order_date": datetime.now(),
            "currency": VALUATION_CURRENCY,
            "rate_to_xof": 1.0,
            "lines": [{
                "product_id": test_product.id,
                "quantity": 10,
                "unit_price": 100.00,
                "discount": 0.00,
                "total": 1000.00,
                "total_xof": 1000.00,
            }],
            "total": 1000.00,
            "total_xof": 1000.00,
            "status": PurchaseStatus.ORDERED.value,
            "created_at": datetime.now(),
        })

        payload = {
            "payee_kind": PayeeKind.SUPPLIER.value,
            "payee_id": str(test_supplier.id),
            "amount": 500.00,
            "currency": VALUATION_CURRENCY,
            "method": PaymentMethod.TRANSFER.value,
            "notes": "Paiement partiel",
        }
        response = await async_client_phase_c.post(
            f"/api/purchases/{purchase['_id']}/payments",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["payee_kind"] == PayeeKind.SUPPLIER.value
        assert data["payee_id"] == str(test_supplier.id)
        assert data["amount"] == 500.00
        assert data["account_id"] == str(test_account.id)

    async def test_payment_to_carrier(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_carrier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
        purchase_repo,
    ):
        """Paiement à un transitaire."""
        purchase = await purchase_repo.create({
            "account_id": test_account.id,
            "user_id": test_account.id,
            "reference": "ACH-2026-0003",
            "type": PurchaseType.INTERNATIONAL.value,
            "supplier_id": test_supplier.id,
            "carrier_id": test_carrier.id,
            "order_date": datetime.now(),
            "currency": VALUATION_CURRENCY,
            "rate_to_xof": 1.0,
            "lines": [{
                "product_id": test_product.id,
                "quantity": 5,
                "unit_price": 50.00,
                "discount": 0.00,
                "total": 250.00,
                "total_xof": 250.00,
            }],
            "total": 250.00,
            "total_xof": 250.00,
            "status": PurchaseStatus.ORDERED.value,
            "created_at": datetime.now(),
        })

        payload = {
            "payee_kind": PayeeKind.CARRIER.value,
            "payee_id": str(test_carrier.id),
            "amount": 150.00,
            "currency": VALUATION_CURRENCY,
            "method": PaymentMethod.CASH.value,
            "notes": "Frais de transport",
        }
        response = await async_client_phase_c.post(
            f"/api/purchases/{purchase['_id']}/payments",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["payee_kind"] == PayeeKind.CARRIER.value


# ============================================================================
# Tests : Dépenses libres associées aux achats
# ============================================================================

class TestPurchaseExpense:
    """Tests de dépenses libres (spec §6, §11, §12)."""

    async def test_create_purchase_expense(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
        purchase_repo,
    ):
        """Ajout d'une dépense libre à un achat."""
        purchase = await purchase_repo.create({
            "account_id": test_account.id,
            "user_id": test_account.id,
            "reference": "ACH-2026-0004",
            "type": PurchaseType.LOCAL.value,
            "supplier_id": test_supplier.id,
            "order_date": datetime.now(),
            "currency": VALUATION_CURRENCY,
            "rate_to_xof": 1.0,
            "lines": [{
                "product_id": test_product.id,
                "quantity": 10,
                "unit_price": 100.00,
                "discount": 0.00,
                "total": 1000.00,
                "total_xof": 1000.00,
            }],
            "total": 1000.00,
            "total_xof": 1000.00,
            "status": PurchaseStatus.ORDERED.value,
            "created_at": datetime.now(),
        })

        payload = {
            "label": "Frais de port",
            "category": "Transport",
            "amount": 50.00,
            "currency": VALUATION_CURRENCY,
            "allocable": True,
            "allocation_method": AllocationMethod.VALUE.value,
            "notes": "Paiement par Virement",
        }
        response = await async_client_phase_c.post(
            f"/api/purchases/{purchase['_id']}/expenses",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["label"] == "Frais de port"
        assert data["category"] == "Transport"
        assert data["amount"] == 50.00

    async def test_create_purchase_expense_non_allocable(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
        purchase_repo,
    ):
        """Dépense non incorporable au coût d'acquisition."""
        purchase = await purchase_repo.create({
            "account_id": test_account.id,
            "user_id": test_account.id,
            "reference": "ACH-2026-0005",
            "type": PurchaseType.LOCAL.value,
            "supplier_id": test_supplier.id,
            "order_date": datetime.now(),
            "currency": VALUATION_CURRENCY,
            "rate_to_xof": 1.0,
            "lines": [{
                "product_id": test_product.id,
                "quantity": 10,
                "unit_price": 100.00,
                "discount": 0.00,
                "total": 1000.00,
                "total_xof": 1000.00,
            }],
            "total": 1000.00,
            "total_xof": 1000.00,
            "status": PurchaseStatus.ORDERED.value,
            "created_at": datetime.now(),
        })

        payload = {
            "label": "Frais bancaires",
            "category": "Banque",
            "amount": 25.00,
            "currency": VALUATION_CURRENCY,
            "allocable": False,
            "notes": "Commission virement",
        }
        response = await async_client_phase_c.post(
            f"/api/purchases/{purchase['_id']}/expenses",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["allocable"] is False


# ============================================================================
# Tests : Soldes calculés (fournisseurs & transitaires)
# ============================================================================

class TestSupplierCarrierBalances:
    """Tests des soldes calculés (spec §14)."""

    async def test_supplier_balance_calculated(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
        purchase_repo,
    ):
        """Solde fournisseur = achats - paiements."""
        # Créer un achat de 500
        await purchase_repo.create({
            "account_id": test_account.id,
            "user_id": ObjectId(test_account.id),
            "reference": "ACH-2026-0005",
            "type": PurchaseType.LOCAL.value,
            "supplier_id": ObjectId(test_supplier.id),
            "order_date": datetime.now(),
            "currency": VALUATION_CURRENCY,
            "rate_to_xof": 1.0,
            "lines": [{
                "product_id": ObjectId(test_product.id),
                "quantity": 5,
                "unit_price": 100.00,
                "discount": 0.00,
                "total": 500.00,
                "total_xof": 500.00,
            }],
            "total": 500.00,
            "total_xof": 500.00,
            "status": PurchaseStatus.ORDERED.value,
            "created_at": datetime.now(),
        })

        # Vérifier le solde
        response = await async_client_phase_c.get(
            f"/api/suppliers/{test_supplier.id}/balance",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["due_xof"] == 500.00  # Pas encore payé
        assert data["purchased_xof"] == 500.00
        assert data["paid_xof"] == 0.0

    async def test_carrier_balance_calculated(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_carrier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
        purchase_repo,
    ):
        """Solde transitaire = paiements reçus."""
        await purchase_repo.create({
            "account_id": test_account.id,
            "user_id": test_account.id,
            "reference": "ACH-2026-0006",
            "type": PurchaseType.INTERNATIONAL.value,
            "supplier_id": test_supplier.id,
            "carrier_id": test_carrier.id,
            "order_date": datetime.now(),
            "currency": VALUATION_CURRENCY,
            "rate_to_xof": 1.0,
            "lines": [{
                "product_id": test_product.id,
                "quantity": 10,
                "unit_price": 50.00,
                "discount": 0.00,
                "total": 500.00,
                "total_xof": 500.00,
            }],
            "total": 500.00,
            "total_xof": 500.00,
            "status": PurchaseStatus.ORDERED.value,
            "created_at": datetime.now(),
        })

        response = await async_client_phase_c.get(
            f"/api/carriers/{test_carrier.id}/balance",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["purchase_count"] == 1


# ============================================================================
# Tests : Liste des achats avec filtres
# ============================================================================

class TestPurchaseListing:
    """Tests de liste des achats (spec §5)."""

    async def test_list_purchases_with_status_filter(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
        purchase_repo,
    ):
        """Filtrage par statut dans la liste."""
        # Créer un achat
        await purchase_repo.create({
            "account_id": test_account.id,
            "user_id": test_account.id,
            "reference": "ACH-2026-0007",
            "type": PurchaseType.LOCAL.value,
            "supplier_id": test_supplier.id,
            "order_date": datetime.now(),
            "currency": VALUATION_CURRENCY,
            "rate_to_xof": 1.0,
            "lines": [{
                "product_id": test_product.id,
                "quantity": 1,
                "unit_price": 100.00,
                "discount": 0.00,
                "total": 100.00,
                "total_xof": 100.00,
            }],
            "total": 100.00,
            "total_xof": 100.00,
            "status": PurchaseStatus.DRAFT.value,
            "created_at": datetime.now(),
        })

        response = await async_client_phase_c.get(
            "/api/purchases?status=ordered",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data

    async def test_list_purchases_with_supplier_filter(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
        purchase_repo,
    ):
        """Filtrage par fournisseur dans la liste."""
        response = await async_client_phase_c.get(
            f"/api/purchases?supplier_id={test_supplier.id}",
            headers=auth_headers,
        )
        assert response.status_code == 200


# ============================================================================
# Tests : Validation des quantités (spec §7)
# ============================================================================

class TestQuantityValidation:
    """Validation des quantités dans les achats (spec §7)."""

    async def test_line_quantity_must_be_positive(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
    ):
        """Quantité de ligne de commande ≥ 1 (Pydantic ge=1)."""
        payload = {
            "type": PurchaseType.LOCAL.value,
            "supplier_id": str(test_supplier.id),
            "order_date": datetime.now().isoformat(),
            "lines": [{
                "product_id": str(test_product.id),
                "quantity": 0,  # Invalide
                "unit_price": 100.00,
                "discount": 0.00,
            }],
        }
        response = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 422

    async def test_line_quantity_not_negative(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
    ):
        """Quantité de ligne négative → rejetée."""
        payload = {
            "type": PurchaseType.LOCAL.value,
            "supplier_id": str(test_supplier.id),
            "order_date": datetime.now().isoformat(),
            "lines": [{
                "product_id": str(test_product.id),
                "quantity": -5,  # Invalide
                "unit_price": 100.00,
                "discount": 0.00,
            }],
        }
        response = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 422

    async def test_line_price_must_be_non_negative(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
    ):
        """Prix unitaire négatif → rejeté."""
        payload = {
            "type": PurchaseType.LOCAL.value,
            "supplier_id": str(test_supplier.id),
            "order_date": datetime.now().isoformat(),
            "lines": [{
                "product_id": str(test_product.id),
                "quantity": 5,
                "unit_price": -10.00,  # Invalide
                "discount": 0.00,
            }],
        }
        response = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers,
            json=payload,
        )
        assert response.status_code == 422


# ============================================================================
# Tests : Isolation inter-comptes
# ============================================================================

class TestPhaseCIntegration:
    """Tests d'intégration couvrant le flux complet Phase C."""

    async def test_fournisseur_carrier_isolation(
        self,
        async_client_phase_c,
        test_account: SimpleNamespace,
        test_account_2: SimpleNamespace,
        auth_headers,  # token pour test_account
        test_user,
    ):
        """Un utilisateur ne peut accéder aux fournisseurs/transitaires d'un autre compte."""
        # Créer un fournisseur dans le compte 2
        from app.repositories import SupplierRepository
        from app.main import app

        supplier_repo = SupplierRepository(app.state.db)
        supplier2 = await supplier_repo.create(
            test_account_2.id,
            name="Fournisseur Compte 2",
        )

        # Tenter de créer un achat vers ce fournisseur depuis le compte 1
        from app.models.product import ProductCreate
        from app.services.product_service import ProductService

        # L'utilisateur du compte 1 tente de créer un achat vers le fournisseur du compte 2
        payload = {
            "type": PurchaseType.LOCAL.value,
            "supplier_id": str(supplier2["_id"]),
            "order_date": datetime.now().isoformat(),
            "lines": [{
                "product_id": "does-not-matter",
                "quantity": 1,
                "unit_price": 100.00,
                "discount": 0.00,
            }],
        }

        # La validation échouera car le fournisseur n'existe pas dans le compte 1
        response = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers,
            json=payload,
        )
        # Le fournisseur n'est pas trouvé dans le compte de l'utilisateur → 404
        assert response.status_code == 404

    async def test_complete_purchase_flow(
        self,
        async_client_phase_c,
        auth_headers,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_category: SimpleNamespace,
        test_product,
        purchase_repo,
    ):
        """Flux complet : achat → dépense → paiement → solde."""
        # 1. Créer un achat
        purchase_resp = await async_client_phase_c.post(
            "/api/purchases",
            headers=auth_headers,
            json={
                "type": PurchaseType.LOCAL.value,
                "supplier_id": str(test_supplier.id),
                "order_date": datetime.now().isoformat(),
                "currency": VALUATION_CURRENCY,
                "lines": [{
                    "product_id": str(test_product.id),
                    "quantity": 10,
                    "unit_price": 100.00,
                    "discount": 0.00,
                }],
            },
        )
        assert purchase_resp.status_code == 201
        purchase = purchase_resp.json()
        purchase_id = purchase["id"]

        # 2. Ajouter une dépense
        expense_resp = await async_client_phase_c.post(
            f"/api/purchases/{purchase_id}/expenses",
            headers=auth_headers,
            json={
                "label": "Frais de douane",
                "category": "Douane",
                "amount": 200.00,
                "currency": VALUATION_CURRENCY,
                "allocable": True,
                "allocation_method": AllocationMethod.VALUE.value,
            },
        )
        assert expense_resp.status_code == 201

        # 3. Faire un paiement
        payment_resp = await async_client_phase_c.post(
            f"/api/purchases/{purchase_id}/payments",
            headers=auth_headers,
            json={
                "payee_kind": PayeeKind.SUPPLIER.value,
                "payee_id": str(test_supplier.id),
                "amount": 500.00,
                "currency": VALUATION_CURRENCY,
                "method": PaymentMethod.TRANSFER.value,
            },
        )
        assert payment_resp.status_code == 201

        # 4. Vérifier le solde fournisseur (1000 - 500 = 500 dû)
        balance_resp = await async_client_phase_c.get(
            f"/api/suppliers/{test_supplier.id}/balance",
            headers=auth_headers,
        )
        assert balance_resp.status_code == 200
        balance = balance_resp.json()
        assert balance["purchased_xof"] == 1000.00
        assert balance["paid_xof"] == 500.00
        assert balance["due_xof"] == 500.00


class TestConcurrentPurchasePayments:
    async def test_simultaneous_payments_cannot_exceed_purchase_due(
        self,
        payment_service,
        payment_repo,
        purchase_repo,
        test_account: SimpleNamespace,
        test_supplier: SimpleNamespace,
        test_product,
    ):
        """Deux paiements simultanés de 60 % ne peuvent pas dépasser un dû de 100 %."""
        purchase = await purchase_repo.create({
            "account_id": test_account.id,
            "user_id": ObjectId(test_account.id),
            "reference": "ACH-CONCURRENT-PAYMENT",
            "type": PurchaseType.LOCAL.value,
            "supplier_id": ObjectId(test_supplier.id),
            "order_date": datetime.now(),
            "currency": VALUATION_CURRENCY,
            "rate_to_xof": 1.0,
            "lines": [{
                "product_id": ObjectId(test_product.id),
                "quantity": 10,
                "unit_price": 100.00,
                "discount": 0.00,
                "total": 1000.00,
                "total_xof": 1000.00,
            }],
            "total": 1000.00,
            "total_xof": 1000.00,
            "status": PurchaseStatus.ORDERED.value,
            "created_at": datetime.now(),
        })

        payload = PurchasePaymentCreate(
            payee_kind=PayeeKind.SUPPLIER,
            payee_id=str(test_supplier.id),
            amount=600.00,
            currency=VALUATION_CURRENCY,
            method=PaymentMethod.TRANSFER,
        )

        results = await asyncio.gather(
            payment_service.create(
                test_account.id, purchase["_id"], test_account.id, payload
            ),
            payment_service.create(
                test_account.id, purchase["_id"], test_account.id, payload
            ),
            return_exceptions=True,
        )

        successes = [result for result in results if not isinstance(result, Exception)]
        failures = [result for result in results if isinstance(result, Exception)]
        assert len(successes) == 1
        assert len(failures) == 1
        assert getattr(failures[0], "code", None) == "PAYMENT_EXCEEDS_DUE"
        assert await payment_repo.total_paid_xof(purchase["_id"], test_account.id) == pytest.approx(600.0)
