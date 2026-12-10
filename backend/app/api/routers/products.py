"""Routes produits (CRUD + listing + statut)."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.api.deps import get_current_user, require_admin, get_product_service
from app.models.product import ProductCreate, ProductPublic, ProductUpdate
from app.services.product_service import ProductService

router = APIRouter(prefix="/products", tags=["products"])


class ProductListResponse(BaseModel):
    items: list[ProductPublic]
    total: int
    page: int
    page_size: int


@router.post("", response_model=ProductPublic, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreate,
    service: ProductService = Depends(get_product_service),
    current_user: dict = Depends(require_admin),
):
    return await service.create(current_user["account_id"], payload)


@router.get("", response_model=ProductListResponse)
async def list_products(
    search: Optional[str] = Query(None, description="Recherche par nom ou SKU"),
    category_id: Optional[str] = Query(None, description="Filtrer par catégorie"),
    active_only: bool = Query(True, description="Produits actifs uniquement"),
    status: Optional[str] = Query(None, description="Filtrer par statut: ok, low, out"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    service: ProductService = Depends(get_product_service),
    current_user: dict = Depends(get_current_user),
):
    items, total = await service.list(
        current_user["account_id"],
        search=search,
        category_id=category_id,
        active_only=active_only,
        status=status,
        page=page,
        page_size=page_size,
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{product_id}", response_model=ProductPublic)
async def get_product(
    product_id: str,
    service: ProductService = Depends(get_product_service),
    current_user: dict = Depends(get_current_user),
):
    return await service.get(product_id, current_user["account_id"])


@router.patch("/{product_id}", response_model=ProductPublic)
async def update_product(
    product_id: str,
    payload: ProductUpdate,
    service: ProductService = Depends(get_product_service),
    current_user: dict = Depends(require_admin),
):
    return await service.update(product_id, current_user["account_id"], payload)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: str,
    service: ProductService = Depends(get_product_service),
    current_user: dict = Depends(require_admin),
):
    await service.delete(product_id, current_user["account_id"])
