import pytest
from django.contrib.auth import get_user_model
from rest_framework import status

User = get_user_model()

REGISTER_URL = "/api/auth/register"
LOGIN_URL = "/api/auth/login"
REFRESH_URL = "/api/auth/refresh"
ACCOUNT_URL = "/api/auth/me"
pytestmark = pytest.mark.django_db


def test_create_user_with_email():
    user = User.objects.create_user(
        email="user@example.com",
        password="Test@1234",
        first_name="Test",
        last_name="User",
    )

    assert user.email == "user@example.com"
    assert user.first_name == "Test"
    assert user.last_name == "User"


def test_password_is_hashed():
    user = User.objects.create_user(
        email="user@example.com",
        password="Test@1234",
    )

    assert user.password != "Test@1234"
    assert user.check_password("Test@1234")


def test_email_is_required():
    with pytest.raises(ValueError):
        User.objects.create_user(
            email="",
            password="Test@1234",
        )


def test_user_is_not_admin_by_default():
    user = User.objects.create_user(
        email="user@example.com",
        password="Test@1234",
    )

    assert user.is_staff is False
    assert user.is_superuser is False
    assert user.is_active is True


def test_create_superuser():
    admin = User.objects.create_superuser(
        email="admin@example.com",
        password="Admin@1234",
    )

    assert admin.is_staff is True
    assert admin.is_superuser is True


def test_email_is_login_identifier():
    assert User.USERNAME_FIELD == "email"


def test_email_is_unique():
    assert User._meta.get_field("email").unique is True


@pytest.fixture
def registration_data():
    return {
        "email": "user@example.com",
        "first_name": "Test",
        "last_name": "User",
        "password": "Test@1234",
    }


def test_successful_registration(api_client, registration_data):
    response = api_client.post(REGISTER_URL, registration_data, format="json")

    assert response.status_code == status.HTTP_201_CREATED
    user = User.objects.get(email=registration_data["email"])
    assert user.check_password(registration_data["password"])
    assert response.data == {
        "id": user.pk,
        "email": registration_data["email"],
        "first_name": registration_data["first_name"],
        "last_name": registration_data["last_name"],
    }


@pytest.mark.parametrize("email", ["user@example.com", "user@EXAMPLE.COM"])
def test_duplicate_email(api_client, registration_data, email):
    User.objects.create_user(email=registration_data["email"])
    registration_data["email"] = email

    response = api_client.post(REGISTER_URL, registration_data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "email" in response.data


def test_invalid_email(api_client, registration_data):
    registration_data["email"] = "invalid-email"

    response = api_client.post(REGISTER_URL, registration_data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "email" in response.data


def test_missing_password(api_client, registration_data):
    registration_data.pop("password")

    response = api_client.post(REGISTER_URL, registration_data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "password" in response.data


@pytest.mark.parametrize("password", ["123", "DistinctName1234"])
def test_weak_password(api_client, registration_data, password):
    registration_data.update(password=password, first_name="DistinctName1234")

    response = api_client.post(REGISTER_URL, registration_data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "password" in response.data


def test_cannot_register_as_admin(api_client, registration_data):
    registration_data.update(is_staff=True, is_superuser=True)

    response = api_client.post(REGISTER_URL, registration_data, format="json")

    assert response.status_code == status.HTTP_201_CREATED
    user = User.objects.get(email=registration_data["email"])
    assert user.is_staff is False
    assert user.is_superuser is False


@pytest.fixture
def credentials(registration_data):
    return {field: registration_data[field] for field in ("email", "password")}


@pytest.fixture
def user(credentials):
    return User.objects.create_user(**credentials)


def test_login_tokens_authenticate_protected_view(api_client, user, credentials):
    credentials["email"] = "user@EXAMPLE.COM"

    response = api_client.post(LOGIN_URL, credentials, format="json")

    assert response.status_code == status.HTTP_200_OK
    assert set(response.data) == {"access", "refresh"}
    protected_response = api_client.get(
        ACCOUNT_URL, headers={"Authorization": f"Bearer {response.data['access']}"}
    )
    assert protected_response.status_code == status.HTTP_200_OK
    assert protected_response.data["id"] == user.pk


def test_login_rejects_invalid_password(api_client, user, credentials):
    credentials["password"] = "WrongPassword123"

    response = api_client.post(LOGIN_URL, credentials, format="json")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_login_rejects_inactive_user(api_client, user, credentials):
    user.is_active = False
    user.save(update_fields=["is_active"])

    response = api_client.post(LOGIN_URL, credentials, format="json")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_refresh_returns_access_token(api_client, user, credentials):
    login = api_client.post(LOGIN_URL, credentials, format="json")
    assert login.status_code == status.HTTP_200_OK

    response = api_client.post(
        REFRESH_URL, {"refresh": login.data["refresh"]}, format="json"
    )

    assert response.status_code == status.HTTP_200_OK
    profile = api_client.get(
        ACCOUNT_URL, headers={"Authorization": f"Bearer {response.data['access']}"}
    )
    assert profile.status_code == status.HTTP_200_OK
    assert profile.data["id"] == user.pk


def test_refresh_rejects_invalid_token(api_client):
    response = api_client.post(
        REFRESH_URL, {"refresh": "invalid-token"}, format="json"
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer invalid-token"}])
def test_current_account_requires_authentication(api_client, headers):
    response = api_client.get(ACCOUNT_URL, headers=headers)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.parametrize("is_staff", [False, True])
def test_current_account_returns_own_profile_and_role(authenticated_client, is_staff):
    account = User.objects.create_user(
        email="viewer@example.com", first_name="View", last_name="User", is_staff=is_staff
    )
    response = authenticated_client(account).get(ACCOUNT_URL)

    assert response.status_code == status.HTTP_200_OK
    assert response.data == {
        "id": account.pk,
        "email": "viewer@example.com",
        "first_name": "View",
        "last_name": "User",
        "is_staff": is_staff,
    }
