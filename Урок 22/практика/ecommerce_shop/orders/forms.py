from django import forms

from .models import Order, Customer


class OrderCreateForm(forms.ModelForm):
    """Order data at checkout"""

    class Meta:
        model = Order
        fields = ['first_name', 'last_name', 'email', 'phone', 'address', 'city']


class CustomerProfileForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ['first_name', 'last_name', 'phone', 'address', 'city']
