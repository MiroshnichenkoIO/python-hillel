"""Форми."""
from decimal import Decimal

from django import forms

from .models import Course


class CourseForm(forms.ModelForm):
    """Курс."""

    class Meta:
        model = Course
        fields = ["title", "slug", "description", "price", "level", "is_published"]
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter title of course...",
                }
            ),
            "slug": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter slug of course...",
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "Enter description of course...",
                }
            ),
            "price": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01"}
            ),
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
            raise forms.ValidationError(
                "Назва не повинна містити слів «test» або «тест»"
            )
        return title

    def clean(self) -> dict:
        """Перевірка."""
        cleaned = super().clean()
        level = cleaned.get("level")
        price = cleaned.get("price")
        if level == "advanced" and price is not None:
            if price < Decimal("500.00"):
                raise forms.ValidationError(
                    "Курс рівня advanced не може коштувати менше 500.00"
                )
        return cleaned
