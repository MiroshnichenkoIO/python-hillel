import pytest
from accounts.forms import UserRegistrationForm


class TestUserRegistrationForm:
    def test_form_valid_data(self):
        form_data = {
            "username": "valid_user",
            "email": "user@example.com",
            "password": "<PASSWORD>",
        }
        form = UserRegistrationForm(data=form_data)
        assert form.is_valid() is True

    def test_form_invalid_username_constrains_admin(self):
        """Check custom validation for username constrains."""
        form_data = {
            "username": "superadmin",
            "email": "user@example.com",
            "password": "StrongPassword123",
        }
        form = UserRegistrationForm(data=form_data)
        assert form.is_valid() is False
        assert "username" in form.errors
        assert "Використання слова 'admin' заборонено!" in form.errors["username"]
