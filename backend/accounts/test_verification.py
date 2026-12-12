import json
import re
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient


pytestmark = pytest.mark.django_db


@pytest.fixture
def signup(settings):
    settings.EMAIL_VERIFICATION_REQUIRED = True
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    client = APIClient()
    credentials = {"email": "new@example.test", "password": "LocalTest!8wQ4"}
    response = client.post("/api/auth/register", credentials, format="json")
    assert response.status_code == 202, response.data
    assert len(mail.outbox) == 1
    code = re.search(r"\b\d{6}\b", mail.outbox[0].body).group()
    assert code not in str(response.data)
    return client, credentials, response.data["challenge"], code


def test_registration_requires_email_confirmation_before_jwt_login(signup):
    client, credentials, challenge, code = signup
    assert client.post("/api/auth/login", credentials, format="json").status_code == 401
    response = client.post("/api/auth/verify-email", {"challenge": challenge, "code": code}, format="json")
    assert response.status_code == 200
    assert response.data["access"]
    assert response.data["account"]["email"] == credentials["email"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/verify-email", {"challenge": challenge, "code": code}, format="json").status_code == 400


def test_confirmation_stops_accepting_codes_after_five_failed_attempts(signup):
    client, _, challenge, code = signup
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert client.post("/api/auth/verify-email", {"challenge": challenge, "code": wrong}, format="json").status_code == 400
    assert client.post("/api/auth/verify-email", {"challenge": challenge, "code": code}, format="json").status_code == 400


def test_pending_signup_can_resume_after_closing_the_page(signup):
    client, credentials, challenge, _ = signup
    resumed = client.post("/api/auth/register", credentials, format="json")
    assert resumed.status_code == 202
    assert resumed.data["challenge"] == challenge
    assert len(mail.outbox) == 1


def test_mismatched_registration_passwords_do_not_create_an_account_or_send_a_code(settings):
    settings.EMAIL_VERIFICATION_REQUIRED = True
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    response = APIClient().post("/api/auth/register", {
        "email": "confirm@example.test",
        "password": "LocalTest!8wQ4",
        "confirm_password": "different",
    }, format="json")

    assert response.status_code == 400
    assert "confirm_password" in response.data
    assert not get_user_model().objects.filter(email="confirm@example.test").exists()
    assert not mail.outbox


def test_expired_code_and_resend_cooldown(signup):
    from .models import EmailVerification

    client, _, challenge, code = signup
    assert client.post("/api/auth/resend-email-code", {"challenge": challenge}, format="json").status_code == 429
    EmailVerification.objects.filter(pk=challenge).update(
        expires_at=timezone.now() - timedelta(seconds=1), last_sent_at=timezone.now() - timedelta(minutes=2)
    )
    assert client.post("/api/auth/verify-email", {"challenge": challenge, "code": code}, format="json").status_code == 400
    assert client.post("/api/auth/resend-email-code", {"challenge": challenge}, format="json").status_code == 204
    assert len(mail.outbox) == 2


def test_login_can_include_current_account_without_another_request():
    user = get_user_model().objects.create_user(email="staff@example.test", password="LocalTest!8wQ4", is_staff=True)
    response = APIClient().post(
        "/api/auth/login?include=account", {"email": user.email, "password": "LocalTest!8wQ4"}, format="json"
    )
    assert response.status_code == 200
    assert response.data["account"]["is_staff"] is True
    assert response.data["access"] and response.data["refresh"]


def test_wrong_password_and_unknown_email_return_the_same_friendly_error():
    user = get_user_model().objects.create_user(email="actual@example.test", password="LocalTest!8wQ4")
    client = APIClient()
    for email in (user.email, "missing@example.test"):
        response = client.post("/api/auth/login", {"email": email, "password": "wrong"}, format="json")
        assert response.status_code == 401
        assert response.data["detail"] == "Email or password is incorrect."


def test_forgot_password_uses_a_one_time_code_and_revokes_old_tokens(settings):
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    client = APIClient()
    credentials = {"email": "reset@example.test", "password": "LocalTest!8wQ4"}
    user = get_user_model().objects.create_user(**credentials, is_staff=True)
    old_tokens = client.post("/api/auth/login", credentials, format="json").data

    start = client.post("/api/auth/forgot-password", {"email": user.email}, format="json")
    unknown = client.post("/api/auth/forgot-password", {"email": "missing@example.test"}, format="json")
    assert start.status_code == unknown.status_code == 202
    assert set(start.data) == set(unknown.data) == {"challenge"}
    assert len(mail.outbox) == 1
    code = re.search(r"\b\d{6}\b", mail.outbox[0].body).group()
    challenge = start.data["challenge"]
    password = "ChangedPassword!84p"
    assert client.post("/api/auth/reset-password", {
        "challenge": challenge, "code": code, "password": password,
    }, format="json").status_code == 400
    assert client.post("/api/auth/verify-email", {"challenge": challenge, "code": code}, format="json").status_code == 400
    wrong = "000000" if code != "000000" else "111111"
    assert client.post("/api/auth/verify-reset-code", {"challenge": challenge, "code": wrong}, format="json").status_code == 400
    check = client.post("/api/auth/verify-reset-code", {"challenge": challenge, "code": code}, format="json")
    assert check.status_code == 200
    assert client.post("/api/auth/verify-reset-code", {"challenge": challenge, "code": code}, format="json").status_code == 400
    assert user.check_password(credentials["password"])
    payload = {"challenge": challenge, "reset_token": check.data["reset_token"], "password": password, "confirm_password": password}
    assert client.post("/api/auth/reset-password", {**payload, "confirm_password": "different"}, format="json").status_code == 400
    assert client.post("/api/auth/reset-password", payload, format="json").status_code == 204
    assert client.post("/api/auth/reset-password", payload, format="json").status_code == 400
    assert client.post("/api/auth/login", credentials, format="json").status_code == 401
    assert client.post("/api/auth/login", {**credentials, "password": payload["password"]}, format="json").status_code == 200
    assert client.post("/api/auth/refresh", {"refresh": old_tokens["refresh"]}, format="json").status_code == 401
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_tokens['access']}")
    assert client.get("/api/auth/me").status_code == 401
    user.refresh_from_db()
    assert user.is_staff is True


def test_email_codes_use_brevo_transactional_https(settings, monkeypatch):
    from .models import EmailVerification
    from .verification import _deliver

    settings.BREVO_API_KEY = "test-key-not-a-secret"
    settings.AFTERHOURS_EMAIL_FROM = "Afterhours <verified@example.test>"

    class Delivery:
        status = 201

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def capture(request, timeout):
        assert request.full_url == "https://api.brevo.com/v3/smtp/email"
        assert request.get_header("Api-key") == settings.BREVO_API_KEY
        assert timeout == 8
        payload = json.loads(request.data)
        assert payload["sender"] == {"name": "Afterhours", "email": "verified@example.test"}
        assert payload["to"] == [{"email": "recipient@example.test"}]
        assert "123456" in payload["textContent"]
        return Delivery()

    monkeypatch.setattr("accounts.verification.urlopen", capture)
    _deliver("recipient@example.test", "123456", EmailVerification.Purpose.RESET)
