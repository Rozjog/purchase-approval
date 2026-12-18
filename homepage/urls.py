from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path, reverse_lazy

from users.forms import LoginForm

from . import views


app_name = "homepage"

urlpatterns = [
    path(
        "",
        views.HomePageView.as_view(),
        name="index",
    ),
    path(
        "login/",
        LoginView.as_view(
            form_class=LoginForm,
            template_name="homepage/login.html",
            next_page=reverse_lazy("homepage:index"),
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path(
        "logout/",
        LogoutView.as_view(
            next_page=reverse_lazy("homepage:index"),
        ),
        name="logout",
    ),
]
