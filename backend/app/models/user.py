from enum import StrEnum

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class Role(StrEnum):
    ADMIN = "admin"
    USER = "user"


class User(BaseModel):
    """Document utilisateur (représente aussi le document Mongo, sans hash)."""

    model_config = ConfigDict(extra="ignore")

    id: str
    account_id: str
    full_name: str
    email: str
    role: Role
    active: bool = True


class UserPublic(BaseModel):
    """Version renvoyée par l'API : jamais le hash du mot de passe."""

    model_config = ConfigDict(extra="ignore")

    id: str
    account_id: str
    account_name: str = ""
    full_name: str
    email: str
    role: Role


class Register(BaseModel):
    """Inscription : crée le compte commercial + l'administrateur du compte."""

    account_name: str = Field(min_length=2, max_length=120, strip_whitespace=True)
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
