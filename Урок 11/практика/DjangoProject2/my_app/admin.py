from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.db.models import Count, F, QuerySet, Sum
from django.http import HttpRequest
from django.utils.html import format_html

from .models import (
    Article,
    Book,
    Category,
    Course,
    CustomUser,
    Lesson,
    Order,
    OrderItem,
    Product,
    Student,
    Warehouse,
    WarehouseStock,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    """Категорії."""

    list_display = ["name", "courses_count"]
    search_fields = ["name"]

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        """Вибірка."""
        return super().get_queryset(request).annotate(total=Count("courses"))

    @admin.display(description="Курсів", ordering="total")
    def courses_count(self, obj: Category) -> int:
        """Кількість."""
        return obj.total


class LessonInline(admin.TabularInline):
    """Уроки."""

    model = Lesson
    extra = 1
    fields = ["title", "order", "duration_minutes", "is_free"]


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    """Курси."""

    list_display = [
        "title",
        "category",
        "level",
        "price",
        "is_published",
        "total_duration",
        "price_tag",
    ]
    list_display_links = ["title"]
    list_editable = ["price", "is_published"]
    list_filter = ["category", "level", "is_published"]
    list_select_related = ["category"]
    search_fields = ["title", "slug", "description", "category__name"]
    prepopulated_fields = {"slug": ["title"]}
    list_per_page = 20
    ordering = ["title"]
    actions = ["publish", "unpublish"]
    inlines = [LessonInline]
    fieldsets = [
        ("Основне", {"fields": ["title", "slug", "category", "level"]}),
        ("Опис", {"fields": ["description"], "classes": ["collapse"]}),
        ("Продаж", {"fields": ["price", "is_published"]}),
    ]

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        """Вибірка."""
        return (
            super()
            .get_queryset(request)
            .annotate(lessons_minutes=Sum("lessons__duration_minutes"))
        )

    @admin.display(description="Тривалість, хв", ordering="lessons_minutes")
    def total_duration(self, obj: Course) -> int:
        """Тривалість."""
        return obj.lessons_minutes or 0

    @admin.display(description="Цінник", ordering="price")
    def price_tag(self, obj: Course) -> str:
        """Цінник."""
        color = "green" if obj.price < 5000 else "crimson"
        return format_html('<b style="color: {}">{} грн</b>', color, obj.price)

    @admin.action(description="Опублікувати вибрані курси")
    def publish(self, request: HttpRequest, queryset: QuerySet) -> None:
        """Публікація."""
        updated = queryset.update(is_published=True)
        self.message_user(request, f"Опубліковано курсів: {updated}")

    @admin.action(description="Зняти з публікації")
    def unpublish(self, request: HttpRequest, queryset: QuerySet) -> None:
        """Зняття."""
        updated = queryset.update(is_published=False)
        self.message_user(request, f"Знято з публікації: {updated}")


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    """Студенти."""

    list_display = ["name", "age", "email", "is_active", "enrolled_at"]
    list_filter = ["is_active", "enrolled_at"]
    search_fields = ["name", "email"]
    readonly_fields = ["enrolled_at"]
    date_hierarchy = "enrolled_at"


class OrderItemInline(admin.TabularInline):
    """Позиції."""

    model = OrderItem
    extra = 1
    autocomplete_fields = ["product"]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Замовлення."""

    list_display = ["pk", "warehouse", "status", "created_at", "items_count"]
    list_filter = ["status", "warehouse"]
    list_select_related = ["warehouse"]
    date_hierarchy = "created_at"
    inlines = [OrderItemInline]

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        """Вибірка."""
        return super().get_queryset(request).prefetch_related("items")

    @admin.display(description="Позицій")
    def items_count(self, obj: Order) -> int:
        """Кількість."""
        return len(obj.items.all())


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    """Товари."""

    list_display = ["sku", "title", "base_price", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["sku", "title"]


@admin.register(WarehouseStock)
class WarehouseStockAdmin(admin.ModelAdmin):
    """Залишки."""

    list_display = ["warehouse", "product", "quantity", "reserved_quantity", "free"]
    list_filter = ["warehouse"]
    list_select_related = ["warehouse", "product"]
    autocomplete_fields = ["product"]

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        """Вибірка."""
        return (
            super()
            .get_queryset(request)
            .annotate(free_amount=F("quantity") - F("reserved_quantity"))
        )

    @admin.display(description="Вільно", ordering="free_amount")
    def free(self, obj: WarehouseStock) -> int:
        """Вільно."""
        return obj.free_amount


admin.site.register(Warehouse)

admin.site.site_header = "DjangoProject2 — адміністрування"
admin.site.site_title = "DjangoProject2"
admin.site.index_title = "Розділи"


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    """Книги."""

    list_display = ["title", "author", "published_year"]
    search_fields = ["title", "author"]


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """Статті."""

    list_display = ["title", "author", "created_at"]
    list_filter = ["author"]
    list_select_related = ["author"]


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Користувачі."""

    list_display = ["email", "username", "phone_number", "is_verified"]
    ordering = ["email"]
    fieldsets = UserAdmin.fieldsets + (
        ("Додатково", {"fields": ("phone_number", "is_verified")}),
    )
    add_fieldsets = (
        (None, {"fields": ("email", "username", "phone_number",
                           "password1", "password2")}),
    )
