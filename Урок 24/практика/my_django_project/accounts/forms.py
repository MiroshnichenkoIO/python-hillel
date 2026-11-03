from django import forms


class UserRegistrationForm(forms.Form):
    username = forms.CharField(max_length=30)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)

    def clean_username(self):
        username = self.cleaned_data.get('username')
        if "admin" in username.lower():
            raise forms.ValidationError("Використання слова 'admin' заборонено!")
        return username
