from datetime import datetime
from unittest.mock import Mock

from envirolab_manager.models.user import User
from envirolab_manager.repositories.user_repository import UserRepository
from envirolab_manager.services.user_service import UserService


def test_get_active_lab_technicians():
    # Arrange - opretter et mock repository
    repository = Mock(spec=UserRepository)

    # Opretter fiktive testbrugere
    repository.get_all.return_value = [
        User("1", "Anna", "anna@test.dk", "LAB_TECHNICIAN", True, datetime.now()),
        User("2", "Peter", "peter@test.dk", "LAB_TECHNICIAN", False, datetime.now()),
        User("3", "Bo", "bo@test.dk", "SAMPLER", True, datetime.now()),
    ]

    service = UserService(repository)

    # Act - kalder metoden, vi ønsker at teste
    result = service.get_active_lab_technicians()

    # Assert - kontrollerer resultatet
    assert len(result) == 1
    assert result[0].name == "Anna"
