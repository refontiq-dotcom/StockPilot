"""Routes catégories (CRUD + listing avec comptage)."""

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.api.deps import get_category_service, get_current_user, require_admin
from app.models.category import Category, CategoryCreate, CategoryUpdate, CategoryWithCount
from app.services.category_service import CategoryService

router = APIRouter(prefix="/categories", tags=["categories"])


@router.post("", response_model=Category, status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate,
    service: CategoryService = Depends(get_category_service),
    current_user: dict = Depends(require_admin),  # Seuls les admins gèrent les catégories
):
    return await service.create(current_user["account_id"], payload.name)


@router.get("", response_model=list[CategoryWithCount])
async def list_categories(
    with_count: bool = Query(True, description="Inclure le nombre de produits"),
    service: CategoryService = Depends(get_category_service),
    current_user: dict = Depends(get_current_user),
):
    return await service.list(current_user["account_id"], with_count=with_count)


@router.get("/{category_id}", response_model=Category)
async def get_category(
    category_id: str,
    service: CategoryService = Depends(get_category_service),
    current_user: dict = Depends(get_current_user),
):
    return await service.get(category_id, current_user["account_id"])


@router.patch("/{category_id}", response_model=Category)
async def update_category(
    category_id: str,
    payload: CategoryUpdate,
    service: CategoryService = Depends(get_category_service),
    current_user: dict = Depends(require_admin),
):
    return await service.update(category_id, current_user["account_id"], payload.name)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: str,
    service: CategoryService = Depends(get_category_service),
    current_user: dict = Depends(require_admin),
):
    await service.delete(category_id, current_user["account_id"])
