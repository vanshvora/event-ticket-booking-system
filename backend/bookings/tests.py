from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.contrib.auth import get_user_model
from django.db import connections
from django.utils import timezone
from rest_framework import status

from bookings.models import Booking
from events.models import Event


HISTORY_URL = "/api/bookings/me"
pytestmark = pytest.mark.django_db


@pytest.fixture
def event():
    return Event.objects.create(
        event_code="SHOW-01", name="The Show", venue="City Hall", category="Theatre",
        starts_at=timezone.now() + timedelta(days=1), ticket_price="12.35", seats_available=3,
    )


@pytest.fixture
def book_url(event):
    return f"/api/events/{event.pk}/book"


def test_booking_records_price_and_reduces_available_seats(book_url, event, member, member_client):
    response = member_client.post(book_url, {"tickets": 2}, format="json")

    assert response.status_code == status.HTTP_201_CREATED, response.content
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
def test_invalid_ticket_counts_leave_inventory_unchanged(book_url, event, member_client, payload):
    response = member_client.post(book_url, payload, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "tickets" in response.data
    event.refresh_from_db()
    assert event.seats_available == 3


def test_past_event_cannot_be_booked(book_url, event, member_client):
    event.starts_at = timezone.now() - timedelta(minutes=1)
    event.save(update_fields=["starts_at"])

    response = member_client.post(book_url, {"tickets": 1}, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    event.refresh_from_db()
    assert event.seats_available == 3


@pytest.mark.parametrize(("action", "field"), [("book", "tickets"), ("add-seats", "seats")])
def test_inventory_endpoints_require_authentication(api_client, event, action, field):
    response = api_client.post(f"/api/events/{event.pk}/{action}", {field: 1}, format="json")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_staff_can_add_seats(event, staff_client):
    response = staff_client.post(
        f"/api/events/{event.pk}/add-seats", {"seats": 50}, format="json"
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.data["seats_available"] == 53
    event.refresh_from_db()
    assert event.seats_available == 53


def test_member_cannot_add_seats(event, member_client):
    response = member_client.post(
        f"/api/events/{event.pk}/add-seats", {"seats": 1}, format="json"
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.parametrize("seats", [0, 1.5, 2147483647])
def test_invalid_seat_increases_leave_inventory_unchanged(event, staff_client, seats):
    response = staff_client.post(
        f"/api/events/{event.pk}/add-seats", {"seats": seats}, format="json"
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "seats" in response.data
    event.refresh_from_db()
    assert event.seats_available == 3


def test_event_with_bookings_cannot_be_deleted(book_url, event, member_client, staff_client):
    booking_response = member_client.post(book_url, {"tickets": 1}, format="json")
    assert booking_response.status_code == status.HTTP_201_CREATED

    response = staff_client.delete(f"/api/events/{event.pk}")

    assert response.status_code == status.HTTP_409_CONFLICT
    assert Event.objects.filter(pk=event.pk).exists()


@pytest.mark.django_db(transaction=True)
def test_concurrent_requests_cannot_book_the_same_last_seat(
    authenticated_client, book_url, event, member
):
    event.seats_available = 1
    event.save(update_fields=["seats_available"])
    second_member = get_user_model().objects.create_user(email="other@example.com")
    start = Barrier(2, timeout=10)

    def request_booking(user):
        try:
            client = authenticated_client(user)
            start.wait()
            return client.post(book_url, {"tickets": 1}, format="json").status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(request_booking, (member, second_member)))

    assert sorted(results) == [status.HTTP_201_CREATED, status.HTTP_400_BAD_REQUEST]
    assert event.bookings.count() == 1
    event.refresh_from_db()
    assert event.seats_available == 0


@pytest.fixture
def confirmed_booking(event, member):
    return Booking.objects.create(user=member, event=event, tickets=2, total_price="24.70")


@pytest.fixture
def cancel_url(confirmed_booking):
    return f"/api/bookings/{confirmed_booking.pk}/cancel"


def test_history_includes_only_own_bookings_newest_first(
    confirmed_booking, event, member, member_client, staff
):
    cancelled = Booking.objects.create(
        user=member, event=event, tickets=1, total_price="12.35", status=Booking.Status.CANCELLED
    )
    Booking.objects.create(user=staff, event=event, tickets=1, total_price="12.35")

    response = member_client.get(HISTORY_URL)

    assert response.status_code == status.HTTP_200_OK
    assert [row["id"] for row in response.data] == [cancelled.pk, confirmed_booking.pk]
    assert response.data[0]["status"] == "cancelled"
    assert response.data[0]["event_name"] == event.name
    assert response.data[0]["event_starts_at"] == timezone.localtime(event.starts_at).isoformat()


def test_history_is_empty_for_a_member_without_bookings(member_client):
    response = member_client.get(HISTORY_URL)

    assert response.status_code == status.HTTP_200_OK
    assert response.data == []


def test_booking_history_and_cancellation_require_authentication(api_client, cancel_url):
    assert api_client.get(HISTORY_URL).status_code == status.HTTP_401_UNAUTHORIZED
    assert api_client.post(cancel_url).status_code == status.HTTP_401_UNAUTHORIZED


def test_owner_can_cancel_and_restore_seats_once(cancel_url, confirmed_booking, event, member_client):
    response = member_client.post(cancel_url)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["status"] == "cancelled"
    assert response.data["total_price"] == "24.70"
    assert member_client.post(cancel_url).status_code == status.HTTP_409_CONFLICT
    confirmed_booking.refresh_from_db()
    event.refresh_from_db()
    assert confirmed_booking.status == "cancelled"
    assert event.seats_available == 5


def test_other_member_cannot_cancel_booking(cancel_url, confirmed_booking, event, staff_client):
    response = staff_client.post(cancel_url)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "detail" in response.json()

    confirmed_booking.refresh_from_db()
    event.refresh_from_db()
    assert confirmed_booking.status == "confirmed"
    assert event.seats_available == 3


def test_started_event_booking_cannot_be_cancelled(cancel_url, confirmed_booking, event, member_client):
    event.starts_at = timezone.now() - timedelta(minutes=1)
    event.save(update_fields=["starts_at"])

    response = member_client.post(cancel_url)

    assert response.status_code == status.HTTP_409_CONFLICT
    confirmed_booking.refresh_from_db()
    event.refresh_from_db()
    assert confirmed_booking.status == "confirmed"
    assert event.seats_available == 3


def test_cancellation_rolls_back_if_returned_seats_exceed_the_limit(
    cancel_url, confirmed_booking, event, member_client
):
    event.seats_available = 2_147_483_647
    event.save(update_fields=["seats_available"])

    response = member_client.post(cancel_url)

    assert response.status_code == status.HTTP_409_CONFLICT
    confirmed_booking.refresh_from_db()
    event.refresh_from_db()
    assert confirmed_booking.status == "confirmed"
    assert event.seats_available == 2_147_483_647


@pytest.mark.django_db(transaction=True)
def test_concurrent_cancellations_restore_seats_once(authenticated_client, cancel_url, event, member):
    start = Barrier(2, timeout=10)

    def request_cancellation():
        try:
            client = authenticated_client(member)
            start.wait()
            return client.post(cancel_url).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        requests = [workers.submit(request_cancellation) for _ in range(2)]
        results = [request.result() for request in requests]

    assert sorted(results) == [status.HTTP_200_OK, status.HTTP_409_CONFLICT]
    event.refresh_from_db()
    assert event.seats_available == 5
