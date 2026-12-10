"""Tests d'isolation multi-tenant (règle 5 du cahier des charges)."""

import pytest
from httpx import AsyncClient

from app.models.product import ProductCreate
from app.models.movement import MovementType
from app.core.security import create_access_token
from app.core.errors import ApiError


class TestAccountIsolation:
    """Un utilisateur ne peut accéder qu'aux données de son propre compte."""

    async def test_products_isolated_by_account(
        self, async_client: AsyncClient, test_account,
        product_service, category_service, test_user_2
    ):
        """Produits du compte A invisibles pour le compte B."""
        # Créer une catégorie dans le compte A
        cat_a = await category_service.create(str(test_account.id), "Épicerie A")

        # Créer un produit dans le compte A
        product_a = await product_service.create(
            str(test_account.id),
            ProductCreate(
                name="Produit Compte A",
                sku="PROD-A",
                category_id=str(cat_a["id"]),
                purchase_price=10.0,
                selling_price=20.0,
                quantity=50,
                minimum_quantity=5,
            ),
        )

        # Token pour le compte B (utilisateur réel du compte B)
        token_b = create_access_token(
            user_id=str(test_user_2.id),
            account_id=str(test_user_2.account_id),
            role="admin",
        )
        headers_b = {"Authorization": f"Bearer {token_b}"}

        # GET /products/{id} doit retourner 404 (pas 403 pour ne pas révéler l'existence)
        response = await async_client.get(f"/api/products/{product_a['id']}", headers=headers_b)
        assert response.status_code == 404

    async def test_categories_isolated_by_account(
        self, async_client: AsyncClient, test_account,
        category_service, test_user_2
    ):
        """Catégories du compte A invisibles pour le compte B."""
        cat_a = await category_service.create(str(test_account.id), "Cat A")

        token_b = create_access_token(
            user_id=str(test_user_2.id),
            account_id=str(test_user_2.account_id),
            role="admin",
        )
        headers_b = {"Authorization": f"Bearer {token_b}"}

        response = await async_client.get(f"/api/categories/{cat_a['id']}", headers=headers_b)
        assert response.status_code == 404

    async def test_list_products_only_own_account(
        self, async_client: AsyncClient, auth_headers, test_account,
        product_service, category_service, test_user_2
    ):
        """List produits ne retourne que ceux du compte connecté."""
        # Créer catégorie dans compte A
        cat_a = await category_service.create(str(test_account.id), "Cat A")

        # Créer catégorie dans compte B
        cat_b = await category_service.create(str(test_user_2.account_id), "Cat B")

        # Créer produits dans les deux comptes
        await product_service.create(
            str(test_account.id),
            ProductCreate(
                name="Prod A1", sku="A1", category_id=str(cat_a["id"]),
                purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1,
            ),
        )

        # Utilisateur réel du compte B
        token_b = create_access_token(
            user_id=str(test_user_2.id),
            account_id=str(test_user_2.account_id),
            role="admin",
        )
        headers_b = {"Authorization": f"Bearer {token_b}"}

        await product_service.create(
            str(test_user_2.account_id),
            ProductCreate(
                name="Prod B1", sku="B1", category_id=str(cat_b["id"]),
                purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1,
            ),
        )

        # Lister avec compte A
        response_a = await async_client.get("/api/products", headers=auth_headers)
        assert response_a.status_code == 200
        data_a = response_a.json()
        assert len(data_a["items"]) == 1
        assert data_a["items"][0]["sku"] == "A1"

        # Lister avec compte B
        response_b = await async_client.get("/api/products", headers=headers_b)
        assert response_b.status_code == 200
        data_b = response_b.json()
        assert len(data_b["items"]) == 1
        assert data_b["items"][0]["sku"] == "B1"

    async def test_movements_isolated_by_account(
        self, async_client: AsyncClient, test_account,
        product_service, movement_service, category_service, test_user, test_user_2
    ):
        """Mouvements du compte A invisibles pour le compte B."""
        # Produit dans compte A
        cat_a = await category_service.create(str(test_account.id), "Cat A")

        prod_a = await product_service.create(
            str(test_account.id),
            ProductCreate(
                name="Prod A", sku="PA", category_id=str(cat_a["id"]),
                purchase_price=10, selling_price=20, quantity=100, minimum_quantity=10,
            ),
        )

        # Mouvement dans compte A
        await movement_service.create(
            str(test_account.id),
            str(test_user.id),
            prod_a["id"],
            MovementType.IN,
            10,
            "Réception",
        )

        # Compte B tente de lister (utilisateur réel du compte B)
        token_b = create_access_token(
            user_id=str(test_user_2.id),
            account_id=str(test_user_2.account_id),
            role="admin",
        )
        headers_b = {"Authorization": f"Bearer {token_b}"}

        response = await async_client.get("/api/movements", headers=headers_b)
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 0

    async def test_dashboard_isolated_by_account(
        self, async_client: AsyncClient, auth_headers, test_account,
        product_service, category_service, test_user_2
    ):
        """Dashboard ne montre que les stats du compte connecté."""
        # Produit dans compte A
        cat_a = await category_service.create(str(test_account.id), "Cat A")

        await product_service.create(
            str(test_account.id),
            ProductCreate(
                name="Prod A", sku="PA", category_id=str(cat_a["id"]),
                purchase_price=100, selling_price=200, quantity=10, minimum_quantity=5,
            ),
        )

        # Token compte B (utilisateur réel du compte B)
        token_b = create_access_token(
            user_id=str(test_user_2.id),
            account_id=str(test_user_2.account_id),
            role="admin",
        )
        headers_b = {"Authorization": f"Bearer {token_b}"}

        # Dashboard compte A
        response_a = await async_client.get("/api/dashboard/summary", headers=auth_headers)
        assert response_a.status_code == 200
        data_a = response_a.json()
        assert data_a["total_products"] == 1
        assert data_a["inventory_value"] == 1000.0  # 10 * 100

        # Dashboard compte B (vide)
        response_b = await async_client.get("/api/dashboard/summary", headers=headers_b)
        assert response_b.status_code == 200
        data_b = response_b.json()
        assert data_b["total_products"] == 0
        assert data_b["inventory_value"] == 0.0


class TestSKUUniquenessPerAccount:
    """SKU unique par compte (règle 6)."""

    async def test_sku_unique_within_account(
        self, product_service, test_account, category_service
    ):
        """Deux produits même SKU dans même compte → erreur."""
        cat = await category_service.create(str(test_account.id), "Épicerie")

        await product_service.create(
            str(test_account.id),
            ProductCreate(
                name="Prod 1", sku="SKU-TEST", category_id=str(cat["id"]),
                purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1,
            ),
        )

        with pytest.raises(ApiError) as exc_info:
            await product_service.create(
                str(test_account.id),
                ProductCreate(
                    name="Prod 2", sku="SKU-TEST", category_id=str(cat["id"]),
                    purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1,
                ),
            )

        assert exc_info.value.code == "SKU_TAKEN"

    async def test_sku_can_repeat_across_accounts(
        self, product_service, test_account, test_account_2, category_service
    ):
        """Même SKU autorisé dans deux comptes différents."""
        # Créer catégorie dans chaque compte
        cat_a = await category_service.create(str(test_account.id), "Cat A")
        cat_b = await category_service.create(str(test_account_2.id), "Cat B")

        # Créer dans compte A
        prod_a = await product_service.create(
            str(test_account.id),
            ProductCreate(
                name="Prod A", sku="SKU-COMMUN", category_id=str(cat_a["id"]),
                purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1,
            ),
        )

        # Créer dans compte B - doit réussir
        prod_b = await product_service.create(
            str(test_account_2.id),
            ProductCreate(
                name="Prod B", sku="SKU-COMMUN", category_id=str(cat_b["id"]),
                purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1,
            ),
        )

        assert prod_a["sku"] == prod_b["sku"] == "SKU-COMMUN"
        assert prod_a["account_id"] != prod_b["account_id"]


class TestCategoryNameUniquenessPerAccount:
    """Nom de catégorie unique par compte (case-insensitive)."""

    async def test_category_name_unique_case_insensitive(
        self, category_service, test_account
    ):
        """Deux catégories même nom (casse différente) dans même compte → erreur."""
        # Noms ASCII : seul la casse diffère (la recherche regex n'ignore pas les accents).
        await category_service.create(str(test_account.id), "Epicerie")

        with pytest.raises(ApiError) as exc_info:
            await category_service.create(str(test_account.id), "epicerie")  # minuscules

        assert exc_info.value.code == "CATEGORY_EXISTS"

    async def test_category_name_can_repeat_across_accounts(
        self, category_service, test_account, test_account_2
    ):
        """Même nom de catégorie autorisé dans deux comptes différents."""
        cat_a = await category_service.create(str(test_account.id), "Épicerie")
        cat_b = await category_service.create(str(test_account_2.id), "Épicerie")

        assert cat_a["name"] == cat_b["name"] == "Épicerie"
        assert cat_a["account_id"] != cat_b["account_id"]