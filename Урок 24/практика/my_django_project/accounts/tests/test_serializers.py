import pytest
from accounts.serializers import UserUpdateSerializer


@pytest.mark.django_db
class TestUserUpdateSerializer:
    def test_serializer_valid_data(self):
        data = {
            "first_name": "Іван",
            "last_name": "Довженко",
            "email": "ivan.d@company.cp",
        }
