from envirolab_manager.models.user import User
from envirolab_manager.repositories.user_repository import UserRepository


class UserService:
    def __init__(self, repository: UserRepository):
        # Modtager repository gennem constructoren
        self.repository = repository

    def get_admin_name(self, uid: str) -> str | None:
        user = self.repository.get_by_uid(uid)
        if user and user.get("active") is True and user.get("role") == "ADMIN":
            return user.get("name")
        return None

    def get_all_users(self) -> list[User]:
        # Henter alle brugere
        return self.repository.get_all()

    def get_active_users(self) -> list[User]:
        # Returnerer kun aktive brugere
        users = self.repository.get_all()
        return [user for user in users if user.active]

    def get_active_lab_technicians(self) -> list[User]:
        # Returnerer kun aktive laboranter
        users = self.get_active_users()

        return [
            user for user in users
            if user.role == "LAB_TECHNICIAN"
        ]
