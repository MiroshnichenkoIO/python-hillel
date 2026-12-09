"""Форми."""
from decimal import Decimal

from django import forms

from .models import Article, Course, Product, Student
from .widgets import BootstrapFormMixin, PriceInput, SkuInput


class FeedbackForm(forms.Form):
    """Відгук."""

    subject = forms.CharField(label="Subject", max_length=100)
    email = forms.EmailField(label="Email")
    message = forms.CharField(label="Message", widget=forms.Textarea)


class StudentForm(forms.ModelForm):
    """Студент."""

    class Meta:
        model = Student
        fields = ["name", "age"]


class CourseForm(forms.ModelForm):
    """Курс."""

    class Meta:
        model = Course
        fields = [
            "title",
            "slug",
            "category",
            "description",
            "price",
            "level",
            "is_published",
        ]
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Enter title of course..."}
            ),
            "slug": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Enter slug of course..."}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "Enter description of course...",
                }
            ),
            "price": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "category": forms.Select(attrs={"class": "form-select"}),
            "level": forms.Select(attrs={"class": "form-select"}),
            "is_published": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean_title(self) -> str:
        """Назва."""
        title = self.cleaned_data["title"].strip()
        if len(title) < 5:
            raise forms.ValidationError("Назва має бути не менше 5 символів")
        lowered = title.lower()
        if "test" in lowered or "тест" in lowered:
            raise forms.ValidationError("Назва не повинна містити слів «test» або «тест»")
        return title

    def clean(self) -> dict:
        """Перевірка."""
        cleaned = super().clean()
        level = cleaned.get("level")
        price = cleaned.get("price")
        if level == Course.Level.ADVANCED and price is not None:
            if price < Decimal("500.00"):
                raise forms.ValidationError(
                    "Курс рівня «Просунутий» не може коштувати менше 500.00"
                )
        return cleaned


class ProductForm(BootstrapFormMixin, forms.ModelForm):
    """Товар."""

    class Meta:
        model = Product
        fields = ["sku", "title", "base_price", "is_active"]
        labels = {
            "sku": "Артикул",
            "title": "Назва",
            "base_price": "Ціна",
            "is_active": "Активний",
        }
        help_texts = {"sku": "Формат: SKU-001"}
        widgets = {
            "sku": SkuInput,
            "base_price": PriceInput,
            "title": forms.TextInput(attrs={"autofocus": True}),
        }

    def clean_sku(self) -> str:
        """Артикул."""
        sku = self.cleaned_data["sku"].strip().upper()
        if not sku.startswith("SKU-"):
            raise forms.ValidationError("Артикул має починатися з SKU-")
        return sku

    def clean_base_price(self) -> Decimal:
        """Ціна."""
        price = self.cleaned_data["base_price"]
        if price <= 0:
            raise forms.ValidationError("Ціна має бути більшою за нуль")
        return price

    def clean(self) -> dict:
        """Перевірка."""
        cleaned = super().clean()
        price = cleaned.get("base_price")
        is_active = cleaned.get("is_active")
        if is_active and price and price > Decimal("100000"):
            raise forms.ValidationError(
                "Товар дорожчий за 100000 не можна одразу робити активним"
            )
        return cleaned


class ArticleForm(forms.ModelForm):
    """Стаття."""

    class Meta:
        model = Article
        fields = ["title", "content"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "content": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
        }
