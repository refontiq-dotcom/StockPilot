from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class Category(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    account_id: str
    name: str
    created_at: datetime


class CategoryWithCount(Category):
    product_count: int = 0


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80, strip_whitespace=True)


class CategoryUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=80, strip_whitespace=True)
