"""Routes Clients : suivi des clients du vendeur."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.api.deps import get_current_user, get_db
from app.core.errors import not_found
from app.models.customer import Customer, CustomerCreate, CustomerUpdate
from app.repositories import Database
from app.repositories.customers import CustomerRepository


router = APIRouter(prefix="/customers", tags=["customers"])


class CustomerListResponse(BaseModel):
    items: list[Customer]
    total: int
    page: int
    page_size: int


def get_customer_repo(db: Database = Depends(get_db)) -> CustomerRepository:
    return CustomerRepository(db)


@router.get("", response_model=CustomerListResponse)
async def list_customers(
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
    repo: CustomerRepository = Depends(get_customer_repo),
):
    items, total = await repo.list(
        current_user["account_id"],
        search=search,
        page=page,
        page_size=page_size,
    )
    return CustomerListResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=Customer, status_code=status.HTTP_201_CREATED)
async def create_customer(
    data: CustomerCreate,
    current_user: dict = Depends(get_current_user),
    repo: CustomerRepository = Depends(get_customer_repo),
):
    existing = await repo.find_by_phone(current_user["account_id"], data.phone)
    if existing:
        updated = await repo.update(
            existing["id"],
            current_user["account_id"],
            name=data.name,
            notes=data.notes,
        )
        return updated
    return await repo.create(
        current_user["account_id"],
        name=data.name,
        phone=data.phone,
        notes=data.notes,
    )


@router.patch("/{customer_id}", response_model=Customer)
async def update_customer(
    customer_id: str,
    data: CustomerUpdate,
    current_user: dict = Depends(get_current_user),
    repo: CustomerRepository = Depends(get_customer_repo),
):
    updated = await repo.update(
        customer_id,
        current_user["account_id"],
        **data.model_dump(exclude_unset=True),
    )
    if updated is None:
        raise not_found("Client introuvable.")
    return updated
