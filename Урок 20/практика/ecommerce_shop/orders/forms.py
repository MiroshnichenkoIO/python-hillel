from django import forms

from .models import Customer


class CustomerForm(forms.ModelForm):
    """Customer data at checkout"""

    class Meta:
        model = Customer
        fields = ('first_name', 'last_name', 'email', 'phone', 'address', 'city')
