from django.urls import path

from . import google, views

urlpatterns = [
    path("csrf/", views.CsrfView.as_view()),
    path("register/", views.RegisterView.as_view()),
    path("login/", views.LoginView.as_view()),
    path("refresh/", views.RefreshView.as_view()),
    path("logout/", views.LogoutView.as_view()),
    path("me/", views.MeView.as_view()),
    path("password/", views.PasswordView.as_view()),
    path("delete/", views.DeleteAccountView.as_view()),
    path("logout-others/", views.LogoutOthersView.as_view()),
    path("reset/request/", views.ResetRequestView.as_view()),
    path("reset/confirm/", views.ResetConfirmView.as_view()),
    path("google/start/", google.StartView.as_view()),
    path("google/go/", google.go),
    path("google/callback/", google.callback),
    path("google/poll/", google.PollView.as_view()),
    path("google/token/", google.TokenView.as_view()),
]
