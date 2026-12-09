"""Ті самі views, але класами."""
from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.core.mail import send_mail
from django.db.models import F, Prefetch
from django.http import HttpResponse
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    FormView,
    ListView,
    TemplateView,
    UpdateView,
)

from .forms import CourseForm, FeedbackForm, ProductForm
from .managers import InsufficientStock
from .models import Course, Order, OrderItem, Product, WarehouseStock
from .queries import products_to_watch


class TextView(View):
    """Текстова відповідь."""

    def get(self, request, *args, **kwargs) -> HttpResponse:
        return HttpResponse(
            "\n".join(self.get_lines()), content_type="text/plain; charset=utf-8"
        )

    def get_lines(self) -> list[str]:
        raise NotImplementedError


class IndexView(TextView):
    """Меню."""

    def get_lines(self) -> list[str]:
        return [
            "CBV-версії:",
            "Задача 1: /cbv/watch/",
            "Задача 2: /cbv/stocks/",
            "          /cbv/reserve/?warehouse_id=1&product_id=2&quantity=3",
            "Задача 3: /cbv/orders/",
            "Форма:    /cbv/products/ , /cbv/products/add/",
            "Курси:    /cbv/courses/ , /cbv/courses/add/ , /cbv/courses/<pk>/edit/",
            "Відгук:   /cbv/feedback/",
        ]


class CourseListView(ListView):
    """Список."""

    model = Course
    template_name = "my_app/course_list.html"
    context_object_name = "courses"


class CourseCreateView(SuccessMessageMixin, CreateView):
    """Створення."""

    form_class = CourseForm
    template_name = "my_app/course_form.html"
    success_url = reverse_lazy("cbv_course_list")
    success_message = "Створено курс «%(title)s»"
    extra_context = {"title": "Новий курс"}


class CourseUpdateView(SuccessMessageMixin, UpdateView):
    """Редагування."""

    model = Course
    form_class = CourseForm
    template_name = "my_app/course_form.html"
    success_url = reverse_lazy("cbv_course_list")
    success_message = "Збережено курс «%(title)s»"

    def get_context_data(self, **kwargs) -> dict:
        context = super().get_context_data(**kwargs)
        context["title"] = f"Курс «{self.object.title}»"
        return context


class CourseDeleteView(DeleteView):
    """Видалення."""

    model = Course
    template_name = "my_app/course_confirm_delete.html"
    context_object_name = "course"
    success_url = reverse_lazy("cbv_course_list")

    def form_valid(self, form) -> HttpResponse:
        messages.warning(self.request, f"Видалено курс «{self.object.title}»")
        return super().form_valid(form)


class FeedbackView(SuccessMessageMixin, FormView):
    """Відгук."""

    form_class = FeedbackForm
    template_name = "my_app/course_form.html"
    success_url = reverse_lazy("cbv_feedback")
    success_message = "Дякуємо, відгук надіслано"
    extra_context = {"title": "Зворотний зв'язок"}

    def form_valid(self, form) -> HttpResponse:
        send_mail(
            subject=form.cleaned_data["subject"],
            message=form.cleaned_data["message"],
            from_email=form.cleaned_data["email"],
            recipient_list=["admin@example.com"],
        )
        return super().form_valid(form)


class ProductListView(ListView):
    """Список."""

    queryset = Product.objects.order_by("sku")
    template_name = "my_app/product_list.html"
    context_object_name = "products"


class ProductCreateView(SuccessMessageMixin, CreateView):
    """Створення."""

    form_class = ProductForm
    template_name = "my_app/product_form.html"
    success_url = reverse_lazy("cbv_product_list")
    success_message = "Додано товар %(sku)s"


class InfoView(TemplateView):
    """Інфо."""

    template_name = "my_app/index.html"
    extra_context = {"info": "password"}


class WatchView(TextView):
    """Задача 1."""

    def get_lines(self) -> list[str]:
        lines = ["Задача 1. Активні товари: вільних < 5 або ціна > 2000, є в Києві", ""]
        for product in products_to_watch():
            lines.append(
                f"{product.sku}  {product.title:<10} ціна {product.base_price:>10}  "
                f"вільно {product.free_total}"
            )
        return lines


class StocksView(TextView):
    """Задача 2."""

    def get_lines(self) -> list[str]:
        stocks = (
            WarehouseStock.objects.select_related("warehouse", "product")
            .annotate(free=F("quantity") - F("reserved_quantity"))
            .order_by("warehouse__name", "product__sku")
        )
        lines = ["Задача 2. Залишки (склад#id / товар#id: кількість / резерв / вільно)", ""]
        for stock in stocks:
            lines.append(
                f"{stock.warehouse.name}#{stock.warehouse_id} / "
                f"{stock.product.sku}#{stock.product_id}: "
                f"{stock.quantity} / {stock.reserved_quantity} / {stock.free}"
            )
        lines += ["", "Резерв: /cbv/reserve/?warehouse_id=1&product_id=2&quantity=3"]
        return lines


class ReserveView(TextView):
    """Резервування."""

    def get_lines(self) -> list[str]:
        try:
            stock = WarehouseStock.objects.reserve(
                warehouse_id=int(self.request.GET["warehouse_id"]),
                product_id=int(self.request.GET["product_id"]),
                quantity=int(self.request.GET["quantity"]),
            )
            return [f"OK: {stock}, резерв {stock.reserved_quantity}, "
                    f"вільно {stock.available}"]
        except InsufficientStock as err:
            return [f"Відмова: {err}"]
        except (KeyError, ValueError, WarehouseStock.DoesNotExist) as err:
            return [f"Помилка параметрів: {err!r}"]


class OrdersReportView(TextView):
    """Задача 3."""

    def get_lines(self) -> list[str]:
        big_items = OrderItem.objects.filter(quantity__gt=1).select_related("product")
        orders = (
            Order.objects.select_related("warehouse")
            .prefetch_related(Prefetch("items", queryset=big_items))
            .order_by("-created_at")
        )
        lines = ["Задача 3. Замовлення (позиції з quantity > 1)", ""]
        for order in orders:
            lines.append(f"№{order.pk} {order.get_status_display()} — "
                         f"{order.warehouse.name} ({order.warehouse.city})")
            for item in order.items.all():
                lines.append(f"    {item.product.sku} {item.product.title}: "
                             f"{item.quantity} × {item.price_at_order}")
            lines.append("")
        return lines
