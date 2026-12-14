from google.cloud.firestore import Client
from google.cloud.firestore_v1.base_query import FieldFilter

from envirolab_manager.models.user import User


class UserRepository:
    def __init__(self, db: Client):
        # Modtager databaseforbindelsen gennem constructoren
        self.db = db

    def get_by_uid(self, uid: str) -> dict | None:
        # Firebase UID er et felt, ikke dokumentets ID. Afvis tvetydige opslag.
        query = self.db.collection("users").where(filter=FieldFilter("uid", "==", uid))
        matches = list(query.limit(2).stream())
        return matches[0].to_dict() if len(matches) == 1 else None

    def get_all(self) -> list[User]:
        # Henter alle dokumenter fra users-collection
        documents = self.db.collection("users").stream()

        users: list[User] = []

        for document in documents:
            data = document.to_dict()

            # Springer dokumentet over, hvis der ikke er data
            if data is None:
                continue

            # Konverterer Firestore-dokumentet til et User-objekt
            user = User(
                id=document.id,
                name=data["name"],
                email=data["email"],
                role=data["role"],
                active=data["active"],
                created_at=data["createdAt"],
            )

            users.append(user)

        return users
