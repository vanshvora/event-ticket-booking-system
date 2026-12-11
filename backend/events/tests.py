from datetime import datetime, time, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient


EVENTS_URL = "/api/events"
SEARCH_URL = "/api/events/search"
pytestmark = pytest.mark.django_db


@pytest.fixture
def member_client():
    user = get_user_model().objects.create_user(email="member@example.com")
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def admin_client():
    admin = get_user_model().objects.create_superuser(email="staff@example.com")
    client = APIClient()
    client.force_authenticate(user=admin)
    return client


@pytest.fixture
def event_data():
    local_date = timezone.localdate() + timedelta(days=2)
    starts_at = datetime.combine(local_date, time(0, 15), timezone.get_default_timezone())
    return {
        "event_code": "JAZZ-01",
        "name": "Late Night Jazz",
        "venue": "City Hall",
        "category": "Concert",
        "starts_at": starts_at.isoformat(),
        "ticket_price": "25.50",
        "seats_available": 50,
    }


@pytest.fixture
def create_event(admin_client, event_data):
    def create(**changes):
        response = admin_client.post(EVENTS_URL, {**event_data, **changes}, format="json")
        assert response.status_code == status.HTTP_201_CREATED, response.content
        return response.data

    return create


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("get", EVENTS_URL),
        ("get", SEARCH_URL),
        ("post", EVENTS_URL),
        ("put", f"{EVENTS_URL}/1"),
        ("delete", f"{EVENTS_URL}/1"),
    ],
)
def test_event_routes_require_authentication(method, url):
    response = getattr(APIClient(), method)(url)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.parametrize(
    ("method", "url"),
    [("post", EVENTS_URL), ("put", f"{EVENTS_URL}/1"), ("delete", f"{EVENTS_URL}/1")],
)
def test_only_staff_can_write_events(member_client, method, url):
    response = getattr(member_client, method)(url)

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_admin_creates_event(member_client, create_event, event_data):
    created = create_event()

    response = member_client.get(EVENTS_URL)

    assert response.status_code == status.HTTP_200_OK
    assert response.data == [{"id": created["id"], **event_data}]


def test_admin_updates_event(admin_client, create_event, event_data):
    event = create_event()
    updated = {**event_data, "name": "Jazz Encore", "ticket_price": "30.00"}

    response = admin_client.put(f"{EVENTS_URL}/{event['id']}", updated, format="json")

    assert response.status_code == status.HTTP_200_OK
    assert response.data == {"id": event["id"], **updated}


def test_admin_deletes_event(admin_client, member_client, create_event):
    event = create_event()

    response = admin_client.delete(f"{EVENTS_URL}/{event['id']}")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert member_client.get(EVENTS_URL).data == []


def test_create_rejects_duplicate_event_code(admin_client, create_event, event_data):
    create_event()

    response = admin_client.post(EVENTS_URL, event_data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "event_code" in response.data


def test_update_rejects_duplicate_event_code(admin_client, create_event, event_data):
    create_event()
    other = create_event(event_code="OTHER")

    response = admin_client.put(f"{EVENTS_URL}/{other['id']}", event_data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "event_code" in response.data


@pytest.mark.parametrize(("field", "value"), [("ticket_price", "-0.01"), ("seats_available", -1)])
def test_create_rejects_negative_price_or_seat_count(admin_client, event_data, field, value):
    response = admin_client.post(EVENTS_URL, {**event_data, field: value}, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert field in response.data


def test_list_returns_upcoming_events_in_start_order(member_client, create_event):
    now = timezone.now()
    later = create_event(event_code="LATER", starts_at=(now + timedelta(days=3)).isoformat())
    create_event(event_code="PAST", starts_at=(now - timedelta(days=1)).isoformat())
    sooner = create_event(event_code="SOONER", starts_at=(now + timedelta(days=1)).isoformat())

    response = member_client.get(EVENTS_URL)

    assert response.status_code == status.HTTP_200_OK
    assert [event["id"] for event in response.data] == [sooner["id"], later["id"]]


@pytest.mark.parametrize("field", ["name", "venue", "category", "date_range", "price_range"])
def test_search_filters_upcoming_events(member_client, create_event, event_data, field):
    expected = create_event()
    create_event(event_code="PAST", starts_at=(timezone.now() - timedelta(days=1)).isoformat())
    event_date = datetime.fromisoformat(event_data["starts_at"]).date()
    cases = {
        "name": ({"name": "jazz"}, {"name": "Tennis Finals"}),
        "venue": ({"venue": "city"}, {"venue": "Stadium"}),
        "category": ({"category": "concert"}, {"category": "Sports"}),
        "date_range": (
            {"date_from": event_date.isoformat(), "date_to": event_date.isoformat()},
            {"starts_at": (timezone.now() + timedelta(days=5)).isoformat()},
        ),
        "price_range": (
            {"min_price": "25.50", "max_price": "25.50"},
            {"ticket_price": "25.51"},
        ),
    }
    filters, changes = cases[field]
    create_event(event_code="OTHER", **changes)

    response = member_client.get(SEARCH_URL, filters)

    assert response.status_code == status.HTTP_200_OK
    assert [event["id"] for event in response.data] == [expected["id"]]


@pytest.mark.parametrize(("field", "value"), [("date_from", "tomorrow"), ("min_price", "cheap")])
def test_search_rejects_malformed_filters(member_client, field, value):
    response = member_client.get(SEARCH_URL, {field: value})

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert field in response.data
