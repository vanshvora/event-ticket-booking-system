from django.urls import path

from .views import (
    CurrentAccountView, ForgotPasswordView, LoginView, RefreshView, RegistrationView,
    ResendEmailCodeView, ResetPasswordView, VerifyEmailView, VerifyResetCodeView,
)


app_name = "accounts"

urlpatterns = [
    path("register", RegistrationView.as_view(), name="register"),
    path("verify-email", VerifyEmailView.as_view(), name="verify-email"),
    path("resend-email-code", ResendEmailCodeView.as_view(), name="resend-email-code"),
    path("login", LoginView.as_view(), name="login"),
    path("refresh", RefreshView.as_view(), name="refresh"),
    path("forgot-password", ForgotPasswordView.as_view(), name="forgot-password"),
    path("verify-reset-code", VerifyResetCodeView.as_view(), name="verify-reset-code"),
    path("reset-password", ResetPasswordView.as_view(), name="reset-password"),
    path("me", CurrentAccountView.as_view(), name="me"),
]
