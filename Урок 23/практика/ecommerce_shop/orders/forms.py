from django import forms

from .models import Order, Customer
from django.utils.translation import gettext_lazy as _


class OrderCreateForm(forms.ModelForm):
    """Order data at checkout"""

    class Meta:
        model = Order
        fields = ['first_name', 'last_name', 'email', 'phone', 'address', 'city']


class CustomerProfileForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ['first_name', 'last_name', 'phone', 'address', 'city', 'avatar']
        labels = {
            'first_name': _("Ім'я"),
            'last_name': _("Прізвище"),
            'phone': _("Телефон"),
            'address': _("Адреса доставки"),
            'city': _("Місто"),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if avatar:
            if avatar.size > 2 * 1024 * 1024:
                raise forms.ValidationError("Розмір файлу не повинен перевищувати 2Мб")
            valid_extensions = ['.jpg', '.jpeg', 'png', 'webp']
            if not any(avatar.name.lower().endswith(ext) for ext in valid_extensions):
                raise forms.ValidationError("Дозволені лише формати зображень: JPG, PNG, WEBP")
        return avatar
