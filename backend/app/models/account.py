from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class Account(BaseModel):
    """Compte commercial – données publiques (retournées par l'API)."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    created_at: datetime


class AccountCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120, strip_whitespace=True)
