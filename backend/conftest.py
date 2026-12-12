import pytest
from rest_framework.test import APIClient


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def authenticated_client():
    def make_client(user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    return make_client


@pytest.fixture
def member(django_user_model):
    return django_user_model.objects.create_user(email="member@example.com")


@pytest.fixture
def staff(django_user_model):
    return django_user_model.objects.create_superuser(email="staff@example.com")


@pytest.fixture
def member_client(authenticated_client, member):
    return authenticated_client(member)


@pytest.fixture
def staff_client(authenticated_client, staff):
    return authenticated_client(staff)
