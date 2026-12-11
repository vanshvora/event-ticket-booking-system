from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.contrib.auth import get_user_model
from django.db import connections
from django.utils import timezone
from rest_framework.test import APIClient

from events.models import Event


pytestmark = pytest.mark.django_db


def authenticated_client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def member():
    return get_user_model().objects.create_user(email="buyer@example.com")


@pytest.fixture
def staff():
    return get_user_model().objects.create_superuser(email="staff@example.com")


@pytest.fixture
def event():
    return Event.objects.create(
        event_code="SHOW-01", name="The Show", venue="City Hall", category="Theatre",
        starts_at=timezone.now() + timedelta(days=1), ticket_price="12.35", seats_available=3,
    )


def book(client, event, payload):
    return client.post(f"/api/events/{event.pk}/book", payload, format="json")


def test_booking_records_price_and_reduces_available_seats(event, member):
    response = book(authenticated_client(member), event, {"tickets": 2})

    assert response.status_code == 201, response.content
    from bookings.models import Booking

    booking = Booking.objects.get(pk=response.data["id"])
    assert booking.user == member
    assert booking.event == event
    assert booking.tickets == 2
    assert str(booking.total_price) == "24.70"
    assert response.data["total_price"] == "24.70"
    assert booking.booked_at <= timezone.now()
    assert booking.status == "confirmed"
    event.refresh_from_db()
    assert event.seats_available == 1


@pytest.mark.parametrize("payload", [{}, {"tickets": 0}, {"tickets": -1}, {"tickets": 1.5}, {"tickets": True}, {"tickets": 4}])
def test_invalid_ticket_counts_leave_inventory_unchanged(event, member, payload):
    response = book(authenticated_client(member), event, payload)

    assert response.status_code == 400
    assert "tickets" in response.data
    event.refresh_from_db()
    assert event.seats_available == 3


def test_past_event_cannot_be_booked(event, member):
    event.starts_at = timezone.now() - timedelta(minutes=1)
    event.save(update_fields=["starts_at"])

    assert book(authenticated_client(member), event, {"tickets": 1}).status_code == 400
    event.refresh_from_db()
    assert event.seats_available == 3


@pytest.mark.parametrize(("action", "field"), [("book", "tickets"), ("add-seats", "seats")])
def test_inventory_endpoints_require_authentication(event, action, field):
    response = APIClient().post(f"/api/events/{event.pk}/{action}", {field: 1}, format="json")

    assert response.status_code == 401


def test_admin_can_add_seats(event, staff):
    response = authenticated_client(staff).post(
        f"/api/events/{event.pk}/add-seats", {"seats": 50}, format="json"
    )

    assert response.status_code == 200
    assert response.data["seats_available"] == 53
    event.refresh_from_db()
    assert event.seats_available == 53


def test_member_cannot_add_seats(event, member):
    response = authenticated_client(member).post(
        f"/api/events/{event.pk}/add-seats", {"seats": 1}, format="json"
    )

    assert response.status_code == 403


@pytest.mark.parametrize("seats", [0, 1.5, 2147483647])
def test_invalid_seat_increases_leave_inventory_unchanged(event, staff, seats):
    response = authenticated_client(staff).post(
        f"/api/events/{event.pk}/add-seats", {"seats": seats}, format="json"
    )

    assert response.status_code == 400
    assert "seats" in response.data
    event.refresh_from_db()
    assert event.seats_available == 3


def test_event_with_bookings_cannot_be_deleted(event, member, staff):
    assert book(authenticated_client(member), event, {"tickets": 1}).status_code == 201

    response = authenticated_client(staff).delete(f"/api/events/{event.pk}")

    assert response.status_code == 409
    assert Event.objects.filter(pk=event.pk).exists()


@pytest.mark.django_db(transaction=True)
def test_concurrent_requests_cannot_book_the_same_last_seat(event, member):
    event.seats_available = 1
    event.save(update_fields=["seats_available"])
    second_member = get_user_model().objects.create_user(email="other@example.com")
    start = Barrier(2, timeout=10)

    def request_booking(user):
        try:
            client = authenticated_client(user)
            start.wait()
            return book(client, event, {"tickets": 1}).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(request_booking, (member, second_member)))

    assert sorted(results) == [201, 400]
    assert event.bookings.count() == 1
    event.refresh_from_db()
    assert event.seats_available == 0
