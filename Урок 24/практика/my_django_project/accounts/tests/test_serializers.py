import pytest
from accounts.serializers import UserUpdateSerializer


@pytest.mark.django_db
class TestUserUpdateSerializer:
    def test_serializer_valid_data(self):
        data = {
            "first_name": "Іван",
            "last_name": "Довженко",
            "email": "ivan.d@company.com",
        }
        serializer = UserUpdateSerializer(data=data)
        assert serializer.is_valid() is True
        assert serializer.validated_data['email'] == "ivan.d@company.com"

    def test_serializer_invalid_corporate_email(self):
        data = {
            "first_name": "Іван",
            "last_name": "Довженко",
            "email": "ivan.d@gmail.com",
        }
        serializer = UserUpdateSerializer(data=data)
        assert serializer.is_valid() is False
        assert "email" in serializer.errors
        assert "Дозволені лише корпоративні email-адреси" == "ivan.d@company.com"
