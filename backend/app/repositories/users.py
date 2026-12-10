from typing import Optional

from app.repositories.base import Database


class UserRepository:
    def __init__(self, db: Database):
        self.db = db

    async def create(self, account_id: str, full_name: str, email: str, password_hash: str, role: str = "admin") -> dict:
        doc = {
            "account_id": account_id,
            "full_name": full_name,
            "email": email.lower().strip(),
            "password_hash": password_hash,
            "role": role,
            "active": True,
            "created_at": self.db.now(),
        }
        result = await self.db.users.insert_one(doc)
        doc["_id"] = str(result.inserted_id)
        return doc

    async def get(self, user_id: str) -> Optional[dict]:
        doc = await self.db.users.find_one({"_id": self.db.oid(user_id)})
        if doc:
            doc["_id"] = str(doc["_id"])
            doc["account_id"] = str(doc["account_id"])
        return doc

    async def get_by_email(self, email: str) -> Optional[dict]:
        doc = await self.db.users.find_one({"email": email.lower().strip()})
        if doc:
            doc["_id"] = str(doc["_id"])
            doc["account_id"] = str(doc["account_id"])
        return doc

    async def email_exists(self, email: str) -> bool:
        return await self.db.users.find_one({"email": email.lower().strip()}) is not None
