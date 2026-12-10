import pytest
from django.contrib.auth import get_user_model

User = get_user_model()


@pytest.mark.django_db
class TestUserModel:

    def test_create_user_with_email(self):
        user = User.objects.create_user(
            email="user@example.com",
            password="Test@1234",
            first_name="Test",
            last_name="User",
        )

        assert user.email == "user@example.com"
        assert user.first_name == "Test"
        assert user.last_name == "User"

    def test_password_is_hashed(self):
        user = User.objects.create_user(
            email="user@example.com",
            password="Test@1234",
        )

        assert user.password != "Test@1234"
        assert user.check_password("Test@1234")

    def test_email_is_required(self):
        with pytest.raises(ValueError):
            User.objects.create_user(
                email="",
                password="Test@1234",
            )

    def test_user_is_not_admin_by_default(self):
        user = User.objects.create_user(
            email="user@example.com",
            password="Test@1234",
        )

        assert user.is_staff is False
        assert user.is_superuser is False
        assert user.is_active is True

    def test_create_superuser(self):
        admin = User.objects.create_superuser(
            email="admin@example.com",
            password="Admin@1234",
        )

        assert admin.is_staff is True
        assert admin.is_superuser is True

    def test_email_is_login_identifier(self):
        assert User.USERNAME_FIELD == "email"

    def test_email_is_unique(self):
        assert User._meta.get_field("email").unique is True