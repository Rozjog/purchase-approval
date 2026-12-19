from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import User


class LoginForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Неверное имя пользователя или пароль.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Имя пользователя"
        self.fields["password"].label = "Пароль"


class CustomUserCreationForm(UserCreationForm):

    display_name = forms.CharField(
        max_length=150,
        required=True,
        label="Имя для отображения",
    )

    email = forms.EmailField(
        required=True,
        label="Электронная почта",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
            "username",
            "display_name",
            "email",
        )
        labels = {
            "username": "Логин",
        }

    field_order = [
        "username",
        "display_name",
        "email",
        "password1",
        "password2",
    ]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Этот адрес электронной почты уже используется."
            )

        return email


class UserProfileForm(forms.ModelForm):

    display_name = forms.CharField(
        max_length=150,
        required=True,
        label="Имя для отображения",
    )

    email = forms.EmailField(
        required=True,
        label="Электронная почта",
    )

    class Meta:
        model = User
        fields = ("display_name", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()

        if User.objects.filter(
            email__iexact=email
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(
                "Этот адрес электронной почты уже используется."
            )

        return email
