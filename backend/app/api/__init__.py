from app.api.deps import (
    get_auth_service,
    get_category_service,
    get_current_user,
    get_dashboard_service,
    get_db,
    get_movement_service,
    get_product_service,
    require_admin,
)
from app.api.routers import auth, categories, dashboard, movements, products

__all__ = [
    "auth",
    "categories",
    "dashboard",
    "movements",
    "products",
    "get_auth_service",
    "get_category_service",
    "get_current_user",
    "get_dashboard_service",
    "get_db",
    "get_movement_service",
    "get_product_service",
    "require_admin",
]
