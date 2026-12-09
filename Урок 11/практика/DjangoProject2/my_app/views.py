import datetime
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.mail import send_mail
from django.db.models import F, Prefetch
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, ListView

from .forms import ArticleForm, CourseForm, FeedbackForm, ProductForm
from .managers import InsufficientStock
from .mixins import (
    ActionLoggingMixin,
    AuthorFormMixin,
    NightWorkMixin,
    OwnerQuerysetMixin,
    PageTitleMixin,
)
from .models import Article, Book, Course, Order, OrderItem, Product, WarehouseStock
from .queries import products_to_watch


def text(lines: list[str]) -> HttpResponse:
    """Текстова відповідь."""
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


def index_view(request: HttpRequest) -> HttpResponse:
    return text([
        "Задача 1: /watch/",
        "Задача 2: /stocks/",
        "          /reserve/?warehouse_id=1&product_id=2&quantity=3",
        "Задача 3: /orders/",
        "Форма:    /products/ , /products/add/",
        "Курси:    /courses/ , /courses/add/ , /courses/<pk>/edit/",
        "Відгук:   /feedback/",
        "Книги:    /books/ , /fbv/books/",
        "CBV:      /cbv/",
    ])


def course_list_view(request: HttpRequest) -> HttpResponse:
    """Список."""
    courses = Course.objects.all()
    return render(
        request,
        template_name="my_app/course_list.html",
        context={"courses": courses},
    )


def course_create_view(request: HttpRequest) -> HttpResponse:
    """Створення."""
    form = CourseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        course = form.save()
        messages.success(request, f"Створено курс «{course.title}»")
        return redirect("course_list_view")
    return render(
        request,
        template_name="my_app/course_form.html",
        context={"form": form, "title": "Новий курс"},
    )


def course_edit_view(request: HttpRequest, pk: int) -> HttpResponse:
    """Редагування."""
    course = get_object_or_404(Course, pk=pk)
    form = CourseForm(request.POST or None, instance=course)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Збережено курс «{course.title}»")
        return redirect("course_list_view")
    return render(
        request,
        template_name="my_app/course_form.html",
        context={"form": form, "title": f"Курс «{course.title}»"},
    )


def course_delete_view(request: HttpRequest, pk: int) -> HttpResponse:
    """Видалення."""
    course = get_object_or_404(Course, pk=pk)
    if request.method == "POST":
        course.delete()
        messages.warning(request, f"Видалено курс «{course.title}»")
        return redirect("course_list_view")
    return render(
        request,
        template_name="my_app/course_confirm_delete.html",
        context={"course": course},
    )


def feedback_view(request: HttpRequest) -> HttpResponse:
    """Відгук."""
    if request.method == "POST":
        form = FeedbackForm(request.POST)
        if form.is_valid():
            send_mail(
                subject=form.cleaned_data["subject"],
                message=form.cleaned_data["message"],
                from_email=form.cleaned_data["email"],
                recipient_list=["admin@example.com"],
            )
            messages.success(request, "Дякуємо, відгук надіслано")
            return redirect("feedback_view")
    else:
        form = FeedbackForm()
    return render(
        request,
        template_name="my_app/course_form.html",
        context={"form": form, "title": "Зворотний зв'язок"},
    )


def product_list_view(request: HttpRequest) -> HttpResponse:
    """Список."""
    products = Product.objects.order_by("sku")
    return render(
        request,
        template_name="my_app/product_list.html",
        context={"products": products},
    )


def product_create_view(request: HttpRequest) -> HttpResponse:
    """Створення."""
    if request.method == "POST":
        form = ProductForm(request.POST)
        if form.is_valid():
            product = form.save()
            messages.success(request, f"Додано товар {product.sku}")
            return redirect(reverse("product_list_view"))
    else:
        form = ProductForm()
    return render(
        request,
        template_name="my_app/product_form.html",
        context={"form": form},
    )


def info_view(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        template_name="my_app/index.html",
        context={"info": "password"},
    )


def watch_view(request: HttpRequest) -> HttpResponse:
    """Задача 1."""
    lines = ["Задача 1. Активні товари: вільних < 5 або ціна > 2000, є в Києві", ""]
    for product in products_to_watch():
        lines.append(
            f"{product.sku}  {product.title:<10} ціна {product.base_price:>10}  "
            f"вільно {product.free_total}"
        )
    return text(lines)


def stocks_view(request: HttpRequest) -> HttpResponse:
    """Задача 2."""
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
    lines += ["", "Резерв: /reserve/?warehouse_id=1&product_id=2&quantity=3"]
    return text(lines)


def reserve_view(request: HttpRequest) -> HttpResponse:
    """Резервування."""
    try:
        stock = WarehouseStock.objects.reserve(
            warehouse_id=int(request.GET["warehouse_id"]),
            product_id=int(request.GET["product_id"]),
            quantity=int(request.GET["quantity"]),
        )
        return text([f"OK: {stock}, резерв {stock.reserved_quantity}, "
                     f"вільно {stock.available}"])
    except InsufficientStock as err:
        return text([f"Відмова: {err}"])
    except (KeyError, ValueError, WarehouseStock.DoesNotExist) as err:
        return text([f"Помилка параметрів: {err!r}"])


def orders_report_view(request: HttpRequest) -> HttpResponse:
    """Задача 3."""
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
    return text(lines)


def book_list_fbv(request: HttpRequest) -> HttpResponse:
    """Книги."""
    books = Book.objects.all().order_by("-published_year")
    return render(request, "my_app/book_list.html", {"books": books})


def book_detail_fbv(request: HttpRequest, pk: int) -> HttpResponse:
    """Книга."""
    book = get_object_or_404(Book, pk=pk)
    return render(request, "my_app/book_detail.html", {"book": book})


class BookListView(ListView):
    """List all books, or create a new book."""

    model = Book
    template_name = "my_app/book_list.html"
    context_object_name = "books"
    paginate_by = 5

    def get_queryset(self):
        return Book.objects.all().order_by("title")


class BookDetailView(DetailView):
    """Книга."""

    model = Book
    template_name = "my_app/book_detail.html"
    context_object_name = "book"


class UserArticleListView(
    ActionLoggingMixin, LoginRequiredMixin, OwnerQuerysetMixin, PageTitleMixin, ListView
):
    """Мої статті."""

    action_name = "перегляд своїх статей"
    model = Article
    template_name = "my_app/user_article_list.html"
    context_object_name = "articles"
    page_title = "Мої статті"

    login_url = "/accounts/login/"


def blog_home_view(request: HttpRequest) -> HttpResponse:
    """Головна блогу."""
    article = Article.objects.order_by("-created_at").first()
    return render(request, "index.html", {"article": article})


def about_view(request: HttpRequest) -> HttpResponse:
    """Про мене."""
    context = {
        "name": "Ігор Мірошниченко",
        "profession": "Python-розробник",
        "skills": ["Python", "Django", "SQL", "HTML", "CSS"],
    }
    return render(request, "about.html", context)


def catalog_view(request: HttpRequest) -> HttpResponse:
    """Каталог товарів."""
    products = [
        {
            "title": "Ноутбук Lenovo IdeaPad 5",
            "description": "Легкий ноутбук з екраном 15.6 дюйма, процесором "
                           "Ryzen 7 та 16 ГБ оперативної пам'яті для роботи.",
            "price": Decimal("32999.00"),
            "is_on_sale": True,
            "created_at": datetime.date(2026, 9, 14),
        },
        {
            "title": "Механічна клавіатура",
            "description": "Клавіатура з тихими перемикачами і підсвіткою.",
            "price": Decimal("2450.00"),
            "is_on_sale": False,
            "created_at": datetime.date(2026, 9, 28),
        },
        {
            "title": "Монітор Dell 27",
            "description": "Монітор 27 дюймів з IPS-матрицею, роздільністю "
                           "2560x1440 і регулюванням висоти підставки.",
            "price": Decimal("11800.00"),
            "is_on_sale": True,
            "created_at": datetime.date(2026, 10, 1),
        },
        {
            "title": "Бездротова миша",
            "description": "Тиха миша на батарейці AA, працює до 12 місяців "
                           "без заміни елемента живлення.",
            "price": Decimal("690.00"),
            "is_on_sale": False,
            "created_at": datetime.date(2026, 8, 3),
        },
    ]
    return render(request, "catalog.html", {"products": products})


def custom_page_not_found_view(request: HttpRequest, exception: Exception) -> HttpResponse:
    """Сторінка 404."""
    return render(request, "error/404.html", status=404)


def custom_server_error_view(request: HttpRequest) -> HttpResponse:
    """Сторінка 500."""
    return render(request, "error/500.html", status=500)


class ArticleCreateView(
    ActionLoggingMixin, LoginRequiredMixin, AuthorFormMixin, PageTitleMixin, CreateView
):
    """Нова стаття."""

    action_name = "створення статті"
    model = Article
    form_class = ArticleForm
    template_name = "my_app/article_form.html"
    success_url = reverse_lazy("article_list")
    page_title = "Нова стаття"


class ArticleListView(ActionLoggingMixin, NightWorkMixin, ListView):
    """Усі статті."""

    model = Article
    template_name = "my_app/article_list.html"
    context_object_name = "articles"
    ordering = ["-created_at"]


class ArticleDetailView(ActionLoggingMixin, NightWorkMixin, DetailView):
    """Стаття."""

    model = Article
    template_name = "my_app/article_detail.html"
    context_object_name = "article"
