from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Event


pytestmark = pytest.mark.django_db


@pytest.fixture
def past_event():
    return Event.objects.create(
        event_code="PAST", name="Past Event", venue="Hall", category="Live",
        starts_at=timezone.now() - timedelta(days=1), ticket_price="10.00", seats_available=4,
    )


def client_for_staff(is_staff):
    user = get_user_model().objects.create_user(email="catalog@example.test", is_staff=is_staff)
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_direct_event_link_resolves_after_the_event_starts(past_event):
    client = client_for_staff(False)
    response = client.get(f"/api/events/{past_event.pk}")

    assert response.status_code == 200
    assert response.data["id"] == past_event.pk
    assert client.get("/api/events").data == []


def test_catalog_routes_require_authentication(past_event):
    client = APIClient()
    assert client.get(f"/api/events/{past_event.pk}").status_code == 401
    assert client.get("/api/events/manage").status_code == 401


def test_staff_management_list_includes_past_events(past_event):
    response = client_for_staff(True).get("/api/events/manage")

    assert response.status_code == 200
    assert [event["id"] for event in response.data] == [past_event.pk]


def test_regular_account_cannot_open_staff_management_list():
    assert client_for_staff(False).get("/api/events/manage").status_code == 403


def test_staff_metadata_edit_preserves_inventory(past_event):
    client = client_for_staff(True)
    Event.objects.filter(pk=past_event.pk).update(seats_available=2)
    response = client.patch(f"/api/events/{past_event.pk}", {"name": "Updated"}, format="json")

    assert response.status_code == 200
    past_event.refresh_from_db()
    assert past_event.name == "Updated"
    assert past_event.seats_available == 2


def test_metadata_edit_rejects_stock_updates(past_event):
    response = client_for_staff(True).patch(
        f"/api/events/{past_event.pk}", {"seats_available": 10}, format="json"
    )

    assert response.status_code == 400
    assert "seats_available" in response.data


def test_metadata_edit_requires_staff(past_event):
    response = client_for_staff(False).patch(
        f"/api/events/{past_event.pk}", {"name": "Updated"}, format="json"
    )

    assert response.status_code == 403
