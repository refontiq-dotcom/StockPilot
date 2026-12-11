"""Configuration pytest pour tests backend.

Fixtures partagées : base de données, repositories, services, utilisateurs de test.
"""

import os
import sys
from types import SimpleNamespace
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient

# Définir les variables d'environnement AVANT d'importer l'app.
# Les noms correspondent exactement à ce que lit app/config.py (BaseSettings,
# prefixe vide) : MONGO_URI / MONGO_DB / JWT_EXPIRES_MINUTES.
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("MONGO_URI", "mongodb://127.0.0.1:27017/?replicaSet=rs0")
os.environ.setdefault("MONGO_DB", "stockpilot_test")
os.environ.setdefault("JWT_SECRET", "test-secret-change-in-production")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("JWT_EXPIRES_MINUTES", "30")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173")

# Ajouter le dossier backend au path pour les imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app
from app.core.security import create_access_token, hash_password
from app.repositories.base import Database
from app.repositories.accounts import AccountRepository
from app.repositories.users import UserRepository
from app.repositories.categories import CategoryRepository
from app.repositories.products import ProductRepository
from app.repositories.movements import MovementRepository


# ──────────────────────────────────────────────
# Base de données (session-scoped pour réutiliser la connexion)
# ──────────────────────────────────────────────

@pytest_asyncio.fixture(scope="session")
async def mongo_client() -> AsyncGenerator[AsyncIOMotorClient, None]:
    """Client Motor partagé pour toute la session de test."""
    client = AsyncIOMotorClient(
        os.environ["MONGO_URI"],
        serverSelectionTimeoutMS=5000,
    )
    yield client
    client.close()


@pytest_asyncio.fixture(scope="session")
async def raw_db(mongo_client: AsyncIOMotorClient):
    """Base MongoDB brute (motor) de test."""
    return mongo_client[os.environ["MONGO_DB"]]


@pytest_asyncio.fixture(scope="session")
async def database(raw_db) -> Database:
    """Wrapper Database avec index (instance partagée)."""
    db = Database(raw_db)
    await db.ensure_indexes()
    return db


@pytest_asyncio.fixture(scope="function", autouse=True)
async def clean_db(database: Database) -> AsyncGenerator[None, None]:
    """Nettoie toutes les collections avant chaque test."""
    collections = [
        database.accounts, database.users, database.categories,
        database.products, database.stock_movements, database.login_attempts,
    ]
    for coll in collections:
        await coll.delete_many({})
    yield


# ──────────────────────────────────────────────
# Repositories (function-scoped, dépendent de db)
# ──────────────────────────────────────────────

@pytest_asyncio.fixture
async def account_repo(database: Database) -> AccountRepository:
    return AccountRepository(database)


@pytest_asyncio.fixture
async def user_repo(database: Database) -> UserRepository:
    return UserRepository(database)


@pytest_asyncio.fixture
async def category_repo(database: Database) -> CategoryRepository:
    return CategoryRepository(database)


@pytest_asyncio.fixture
async def product_repo(database: Database) -> ProductRepository:
    return ProductRepository(database)


@pytest_asyncio.fixture
async def movement_repo(database: Database) -> MovementRepository:
    return MovementRepository(database)


# ──────────────────────────────────────────────
# Services (function-scoped)
# ──────────────────────────────────────────────

@pytest_asyncio.fixture
async def product_service(database: Database):
    from app.services.product_service import ProductService
    return ProductService(database)


@pytest_asyncio.fixture
async def category_service(database: Database):
    from app.services.category_service import CategoryService
    return CategoryService(database)


@pytest_asyncio.fixture
async def movement_service(database: Database):
    from app.services.movement_service import MovementService
    return MovementService(database)


@pytest_asyncio.fixture
async def dashboard_service(database: Database):
    from app.services.dashboard_service import DashboardService
    return DashboardService(database)


@pytest_asyncio.fixture
async def auth_service(database: Database):
    from app.services.auth_service import AuthService
    return AuthService(database)


# ──────────────────────────────────────────────
# Données de test : comptes, utilisateurs, catégories
# ──────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_account(account_repo: AccountRepository) -> SimpleNamespace:
    """Compte de test principal."""
    account_dict = await account_repo.create("Boutique Test")
    return SimpleNamespace(id=account_dict["_id"], **account_dict)


@pytest_asyncio.fixture
async def test_account_2(account_repo: AccountRepository) -> SimpleNamespace:
    """Second compte pour tests d'isolation."""
    account_dict = await account_repo.create("Boutique Test 2")
    return SimpleNamespace(id=account_dict["_id"], **account_dict)


@pytest_asyncio.fixture
async def test_user(user_repo: UserRepository, test_account: SimpleNamespace) -> SimpleNamespace:
    """Utilisateur admin du compte principal."""
    pwd_hash = hash_password("MotDePasse123!")
    user_dict = await user_repo.create(
        account_id=test_account.id,
        full_name="Admin Test",
        email="admin@test.com",
        password_hash=pwd_hash,
        role="admin",
    )
    # user_dict contient déjà _id, account_id, role, etc.
    return SimpleNamespace(id=user_dict["_id"], **user_dict)


@pytest_asyncio.fixture
async def test_user_2(user_repo: UserRepository, test_account_2: SimpleNamespace) -> SimpleNamespace:
    """Utilisateur admin du second compte."""
    pwd_hash = hash_password("MotDePasse123!")
    user_dict = await user_repo.create(
        account_id=test_account_2.id,
        full_name="Admin Test 2",
        email="admin2@test.com",
        password_hash=pwd_hash,
        role="admin",
    )
    return SimpleNamespace(id=user_dict["_id"], **user_dict)


@pytest_asyncio.fixture
async def test_user_regular(user_repo: UserRepository, test_account: SimpleNamespace) -> SimpleNamespace:
    """Utilisateur non-admin (role=user) du compte principal."""
    pwd_hash = hash_password("MotDePasse123!")
    user_dict = await user_repo.create(
        account_id=test_account.id,
        full_name="User Regular",
        email="user@test.com",
        password_hash=pwd_hash,
        role="user",
    )
    return SimpleNamespace(id=user_dict["_id"], **user_dict)


@pytest_asyncio.fixture
async def test_category(category_repo: CategoryRepository, test_account: SimpleNamespace) -> SimpleNamespace:
    """Catégorie de test dans le compte principal."""
    cat_dict = await category_repo.create(test_account.id, "Épicerie")
    return SimpleNamespace(id=cat_dict["_id"], **cat_dict)


# ──────────────────────────────────────────────
# Headers d'authentification
# ──────────────────────────────────────────────

@pytest_asyncio.fixture
def auth_headers(test_user: SimpleNamespace, test_account: SimpleNamespace) -> dict:
    """Headers Authorization pour l'utilisateur de test principal."""
    token = create_access_token(
        user_id=str(test_user.id),
        account_id=str(test_user.account_id),
        role=test_user.role,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
def auth_headers_user(test_user_regular: SimpleNamespace, test_account: SimpleNamespace) -> dict:
    """Headers pour utilisateur non-admin."""
    token = create_access_token(
        user_id=str(test_user_regular.id),
        account_id=str(test_user_regular.account_id),
        role=test_user_regular.role,
    )
    return {"Authorization": f"Bearer {token}"}


# ──────────────────────────────────────────────
# Client HTTP (ASGI)
# ──────────────────────────────────────────────

@pytest_asyncio.fixture
async def async_client(database: Database) -> AsyncGenerator[AsyncClient, None]:
    """Client HTTP asynchrone pour tests d'intégration (routes)."""
    # Injecter la base de données dans l'app pour les tests
    app.state.db = database
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client