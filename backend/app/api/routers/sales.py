"""Routes Ventes clients : création, liste, reçu et retours."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.api.deps import get_current_user, get_db
from app.core.errors import not_found
from app.models.sale import Sale, SaleCreate, SaleReturnRequest, SaleStatus
from app.repositories import Database
from app.repositories.sales import SaleRepository
from app.services.sale_service import SaleService


router = APIRouter(prefix="/sales", tags=["sales"])


class SaleListResponse(BaseModel):
    items: list[Sale]
    total: int
    page: int
    page_size: int


def get_sale_service(db: Database = Depends(get_db)) -> SaleService:
    return SaleService(db)


def get_sale_repo(db: Database = Depends(get_db)) -> SaleRepository:
    return SaleRepository(db)


@router.get("", response_model=SaleListResponse)
async def list_sales(
    search: Optional[str] = Query(None),
    status_filter: Optional[SaleStatus] = Query(None, alias="status"),
    customer_id: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
    repo: SaleRepository = Depends(get_sale_repo),
):
    items, total = await repo.list(
        current_user["account_id"],
        search=search,
        status=status_filter.value if status_filter else None,
        customer_id=customer_id,
        page=page,
        page_size=page_size,
    )
    return SaleListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{sale_id}", response_model=Sale)
async def get_sale(
    sale_id: str,
    current_user: dict = Depends(get_current_user),
    repo: SaleRepository = Depends(get_sale_repo),
):
    doc = await repo.get(sale_id, current_user["account_id"])
    if doc is None:
        raise not_found("Vente introuvable.")
    return doc


@router.post("", response_model=Sale, status_code=status.HTTP_201_CREATED)
async def create_sale(
    data: SaleCreate,
    current_user: dict = Depends(get_current_user),
    service: SaleService = Depends(get_sale_service),
):
    return await service.create(current_user["account_id"], current_user["_id"], data)


@router.post("/{sale_id}/return", response_model=Sale)
async def return_sale(
    sale_id: str,
    data: SaleReturnRequest = SaleReturnRequest(),
    current_user: dict = Depends(get_current_user),
    service: SaleService = Depends(get_sale_service),
):
    return await service.return_sale(
        current_user["account_id"],
        current_user["_id"],
        sale_id,
        reason=data.reason,
    )
