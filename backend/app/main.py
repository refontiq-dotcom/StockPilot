"""Point d'entrée FastAPI : configuration, middlewares, routes, cycle de vie."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient

from app.api.routers import auth, carriers, categories, customers, dashboard, movements, products, purchases, receptions, sales, suppliers
from app.config import settings
from app.core.errors import register_exception_handlers
from app.repositories import Database, CurrencyRepository


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    client = AsyncIOMotorClient(settings.mongo_uri)
    db = Database(client[settings.mongo_db])
    await db.ensure_indexes()
    # Catalogue des devises (spéc. §8) : idempotent, XOF + USD/EUR/CNY par défaut.
    await CurrencyRepository(db).seed_catalog()
    app.state.db = db
    app.state.client = client
    yield
    # Shutdown
    client.close()


app = FastAPI(title="StockPilot API", version="1.0.0", lifespan=lifespan)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Handlers d'erreurs uniformisés
register_exception_handlers(app)

# Routes
# Préfixe /api commun : le front (dev : proxy Vite ; prod : nginx) appelle l'API
# en relatif (/api/...). /health reste à la racine pour son utilisation en sondage.
app.include_router(auth.router, prefix="/api")
app.include_router(categories.router, prefix="/api")
app.include_router(products.router, prefix="/api")
app.include_router(purchases.router, prefix="/api")
app.include_router(movements.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(suppliers.router, prefix="/api")
app.include_router(carriers.router, prefix="/api")
app.include_router(receptions.router, prefix="/api")
app.include_router(sales.router, prefix="/api")
app.include_router(customers.router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok"}
