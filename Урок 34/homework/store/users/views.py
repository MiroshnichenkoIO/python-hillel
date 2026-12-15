import logging

from django.contrib.auth import login
from django.contrib.auth.models import Group
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView

from .forms import SignUpForm

logger = logging.getLogger("users")


class SignUpView(CreateView):
    """Реєстрація покупця з автоматичним входом."""

    form_class = SignUpForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("shop:product_list")

    def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Вже увійшов."""
        if request.user.is_authenticated:
            return redirect(self.success_url)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form: SignUpForm) -> HttpResponse:
        """Додає користувача в групу «Покупці» і виконує вхід."""
        response = super().form_valid(form)
        group, _ = Group.objects.get_or_create(name="Покупці")
        self.object.groups.add(group)
        login(self.request, self.object)
        logger.info("Новий користувач: %s", self.object.username)
        return response


def csrf_failure(request: HttpRequest, reason: str = "") -> HttpResponse:
    """Застаріла форма."""
    back = request.path if request.path.startswith("/users/") else "/"
    return render(
        request, "registration/csrf_failure.html", {"back": back}, status=403
    )
