import pytest
from django.urls import reverse
from accounts.tests.factories import UserFactory


@pytest.mark.django_db
class TestUserDashboardViews:
    def test_dashboard_access_authenticated(self, client):
        user = UserFactory()
        client.force_login(user)
        url = reverse('dashboard')
        response = client.get(url)
        assert response.status_code == 200
        assert response.context["user"] == user

    def test_dashboard_redirect_unauthenticated(self, client):
        url = reverse('dashboard')
        response = client.get(url)
        assert response.status_code == 302
        assert "/accounts/login/" in response.url
