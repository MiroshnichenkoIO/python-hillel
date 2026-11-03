import pytest
from accounts.tests.factories import UserFactory


@pytest.mark.django_db
class TestUserModel:
    def test_user_str_representation(self):
        """Check representation of user... """
        user = UserFactory(username="Andriy")
        assert str(user) == "Andriy"

    def test_user_email_normalization(self):
        """Check normalization of user's email address."""
        user = UserFactory(email="TEST.User@example.com")
        assert user.email == "test.user@example.com"
