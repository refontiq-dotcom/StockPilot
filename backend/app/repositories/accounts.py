from datetime import datetime

from app.repositories.base import Database


class AccountRepository:
    def __init__(self, db: Database):
        self.db = db

    async def create(self, name: str) -> dict:
        doc = {
            "name": name,
            "created_at": self.db.now(),
        }
        result = await self.db.accounts.insert_one(doc)
        # insert_one ajoute `_id` (ObjectId) dans doc en place : on le remplace
        # explicitement par sa forme str avant de retourner.
        doc["_id"] = str(result.inserted_id)
        return doc

    async def get(self, account_id: str) -> dict | None:
        doc = await self.db.accounts.find_one({"_id": self.db.oid(account_id)})
        if doc:
            doc["_id"] = str(doc["_id"])
        return doc

    async def exists_email_in_account(self, account_id: str, email: str) -> bool:
        return await self.db.users.find_one({"account_id": account_id, "email": email.lower()}) is not None
