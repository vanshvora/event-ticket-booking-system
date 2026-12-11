from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.contrib.auth import get_user_model
from django.db import connections
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import Booking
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


@pytest.fixture
def confirmed_booking(event, member):
    return Booking.objects.create(user=member, event=event, tickets=2, total_price="24.70")


def cancel(client, booking):
    return client.post(f"/api/bookings/{booking.pk}/cancel")


def test_history_includes_only_own_bookings_newest_first(confirmed_booking, member, staff, event):
    cancelled = Booking.objects.create(
        user=member, event=event, tickets=1, total_price="12.35", status=Booking.Status.CANCELLED
    )
    Booking.objects.create(user=staff, event=event, tickets=1, total_price="12.35")

    response = authenticated_client(member).get("/api/bookings/me")

    assert response.status_code == 200
    assert [row["id"] for row in response.data] == [cancelled.pk, confirmed_booking.pk]
    assert response.data[0]["status"] == "cancelled"
    assert response.data[0]["event_name"] == event.name
    assert response.data[0]["event_starts_at"] == timezone.localtime(event.starts_at).isoformat()


def test_history_is_empty_for_a_member_without_bookings(member):
    response = authenticated_client(member).get("/api/bookings/me")

    assert response.status_code == 200
    assert response.data == []


def test_booking_history_and_cancellation_require_authentication(confirmed_booking):
    assert APIClient().get("/api/bookings/me").status_code == 401
    assert cancel(APIClient(), confirmed_booking).status_code == 401


def test_owner_can_cancel_and_restore_seats_once(confirmed_booking, event, member):
    client = authenticated_client(member)

    response = cancel(client, confirmed_booking)

    assert response.status_code == 200
    assert response.data["status"] == "cancelled"
    assert response.data["total_price"] == "24.70"
    assert cancel(client, confirmed_booking).status_code == 409
    confirmed_booking.refresh_from_db()
    event.refresh_from_db()
    assert confirmed_booking.status == "cancelled"
    assert event.seats_available == 5


def test_other_member_cannot_cancel_booking(confirmed_booking, staff, event):
    response = cancel(authenticated_client(staff), confirmed_booking)

    assert response.status_code == 404
    assert "detail" in response.json()

    confirmed_booking.refresh_from_db()
    event.refresh_from_db()
    assert confirmed_booking.status == "confirmed"
    assert event.seats_available == 3


def test_started_event_booking_cannot_be_cancelled(confirmed_booking, member, event):
    event.starts_at = timezone.now() - timedelta(minutes=1)
    event.save(update_fields=["starts_at"])

    assert cancel(authenticated_client(member), confirmed_booking).status_code == 409
    confirmed_booking.refresh_from_db()
    event.refresh_from_db()
    assert confirmed_booking.status == "confirmed"
    assert event.seats_available == 3


def test_cancellation_rolls_back_if_returned_seats_exceed_the_limit(confirmed_booking, member, event):
    event.seats_available = 2_147_483_647
    event.save(update_fields=["seats_available"])

    assert cancel(authenticated_client(member), confirmed_booking).status_code == 409
    confirmed_booking.refresh_from_db()
    event.refresh_from_db()
    assert confirmed_booking.status == "confirmed"
    assert event.seats_available == 2_147_483_647


@pytest.mark.django_db(transaction=True)
def test_concurrent_cancellations_restore_seats_once(confirmed_booking, member, event):
    start = Barrier(2, timeout=10)

    def request_cancellation():
        try:
            client = authenticated_client(member)
            start.wait()
            return cancel(client, confirmed_booking).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        requests = [workers.submit(request_cancellation) for _ in range(2)]
        results = [request.result() for request in requests]

    assert sorted(results) == [200, 409]
    event.refresh_from_db()
    assert event.seats_available == 5
