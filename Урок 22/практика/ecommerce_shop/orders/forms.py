from django import forms

from .models import Order


class OrderCreateForm(forms.ModelForm):
    """Order data at checkout"""

    class Meta:
        model = Order
        fields = ['first_name', 'last_name', 'email', 'phone', 'address', 'city']
