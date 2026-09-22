"""Моделі уроку 11: усі типи полів, Meta, три види зв'язків, свій менеджер."""
from django.db import models
from django.db.models import Q


class Publisher(models.Model):
    """Видавництво. Сторона «один» у зв'язку 1:N з книгами."""

    name = models.CharField("назва", max_length=100, unique=True)
    country = models.CharField("країна", max_length=50, default="Україна")
    founded = models.PositiveSmallIntegerField("рік заснування", null=True, blank=True)

    class Meta:
        verbose_name = "видавництво"
        verbose_name_plural = "видавництва"
        ordering = ["name"]

    def __str__(self) -> str:
        """Назва видавництва."""
        return self.name


class Author(models.Model):
    """Автор. Сторона M:N — одна книга може мати кількох авторів."""

    name = models.CharField("ім'я", max_length=100)
    birth_year = models.IntegerField("рік народження", null=True, blank=True)

    class Meta:
        verbose_name = "автор"
        verbose_name_plural = "автори"
        ordering = ["name"]

    def __str__(self) -> str:
        """Ім'я автора."""
        return self.name


class BookQuerySet(models.QuerySet):
    """Власні методи-фільтри, які можна ланцюжити."""

    def in_stock(self) -> "BookQuerySet":
        """Лише книги, яких є хоч одна."""
        return self.filter(stock__gt=0)

    def cheaper_than(self, limit: int) -> "BookQuerySet":
        """Книги дешевші за limit."""
        return self.filter(price__lt=limit)

    def active(self) -> "BookQuerySet":
        """Книги, які не зняті з продажу."""
        return self.filter(is_active=True)


class AvailableBookManager(models.Manager):
    """Менеджер, який показує лише те, що можна купити.

    Підміняє базову вибірку через get_queryset() — далі всі методи
    (`filter`, `count`, `all`) працюють уже над звуженим набором.
    """

    def get_queryset(self) -> models.QuerySet:
        """Базова вибірка цього менеджера."""
        return super().get_queryset().filter(is_active=True, stock__gt=0)

    def total_value(self) -> int:
        """Метод менеджера, а не QuerySet: не ланцюжиться далі."""
        return sum(book.price * book.stock for book in self.get_queryset())


class Book(models.Model):
    """Книга. Тут зібрані всі типи полів і всі опції, які розбираємо."""

    class Genre(models.TextChoices):
        """Жанр: у базі короткий код, у формі — підпис."""

        DETECTIVE = "DET", "Детектив"
        FANTASY = "FAN", "Фентезі"
        SCIFI = "SCI", "Фантастика"
        CLASSIC = "CLS", "Класика"

    title = models.CharField("назва", max_length=200)
    slug = models.SlugField("код", unique=True)
    genre = models.CharField(
        "жанр", max_length=3, choices=Genre.choices, default=Genre.CLASSIC
    )
    price = models.DecimalField("ціна", max_digits=8, decimal_places=2)
    pages = models.PositiveIntegerField("сторінок", default=0)
    stock = models.PositiveIntegerField("на складі", default=0)
    published = models.DateField("дата виходу", null=True, blank=True)
    description = models.TextField("опис", blank=True)
    is_active = models.BooleanField("у продажу", default=True, db_index=True)
    created_at = models.DateTimeField("створено", auto_now_add=True)
    updated_at = models.DateTimeField("змінено", auto_now=True)

    publisher = models.ForeignKey(
        Publisher,
        verbose_name="видавництво",
        on_delete=models.PROTECT,
        related_name="books",
        null=True,
        blank=True,
    )
    authors = models.ManyToManyField(
        Author, verbose_name="автори", through="Authorship", related_name="books"
    )

    # Перший оголошений менеджер стає _default_manager.
    objects = BookQuerySet.as_manager()
    available = AvailableBookManager()

    class Meta:
        verbose_name = "книга"
        verbose_name_plural = "книги"
        ordering = ["title"]
        indexes = [
            models.Index(fields=["genre", "price"], name="book_genre_price_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(price__gt=0), name="book_price_positive"),
            models.UniqueConstraint(
                fields=["title", "publisher"], name="book_title_publisher_unique"
            ),
        ]

    def __str__(self) -> str:
        """Назва книги."""
        return self.title


class Authorship(models.Model):
    """Проміжна таблиця M:N із власним полем — роль автора в книзі."""

    class Role(models.TextChoices):
        """Роль у роботі над книгою."""

        AUTHOR = "AUT", "Автор"
        COAUTHOR = "CO", "Співавтор"
        TRANSLATOR = "TR", "Перекладач"

    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    role = models.CharField(max_length=3, choices=Role.choices, default=Role.AUTHOR)

    class Meta:
        verbose_name = "участь"
        verbose_name_plural = "участі"
        constraints = [
            models.UniqueConstraint(
                fields=["book", "author"], name="authorship_unique"
            ),
        ]

    def __str__(self) -> str:
        """Хто над якою книгою і ким."""
        return f"{self.author} — {self.book} ({self.get_role_display()})"


class BookDetail(models.Model):
    """Рідковживані дані книги. Зв'язок 1:1 — окрема таблиця, той самий ключ."""

    book = models.OneToOneField(
        Book, on_delete=models.CASCADE, related_name="detail", primary_key=True
    )
    isbn = models.CharField("ISBN", max_length=17, unique=True)
    weight_g = models.PositiveIntegerField("вага, г", default=0)
    cover = models.CharField("обкладинка", max_length=20, default="тверда")

    class Meta:
        verbose_name = "деталі книги"
        verbose_name_plural = "деталі книг"

    def __str__(self) -> str:
        """ISBN книги."""
        return f"{self.book} / {self.isbn}"
