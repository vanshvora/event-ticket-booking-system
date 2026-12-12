import sqlite3
from decimal import Decimal
from time import sleep

from django.db import OperationalError, transaction
from django.db.models import F
from django.db.models.functions import Now
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError

from events.models import Event
from events.services import MAX_SEATS

from .models import Booking


MAX_TOTAL_PRICE = Decimal("9999999999999.99")


class CancellationConflict(APIException):
    status_code = status.HTTP_409_CONFLICT


def book_tickets(event_id, user, tickets):
    return _retry_sqlite_write(_reserve_and_record, event_id, user, tickets)


def cancel_booking(booking_id, user):
    return _retry_sqlite_write(_cancel_and_restore, booking_id, user)


def _retry_sqlite_write(operation, *args):
    for attempt in range(5):
        try:
            return operation(*args)
        except OperationalError as exc:
            code = getattr(exc.__cause__, "sqlite_errorcode", 0)
            locked = (code & 0xFF) in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED}
            if not locked or attempt == 4:
                raise
            sleep(0.01 * (2 ** attempt))


@transaction.atomic
def _reserve_and_record(event_id, user, tickets):
    events = Event.objects.filter(pk=event_id)
    # Start with a write so SQLite never upgrades a stale read transaction.
    reserved = events.filter(starts_at__gt=Now(), seats_available__gte=tickets).update(
        seats_available=F("seats_available") - tickets
    )
    event = get_object_or_404(events)
    if not reserved:
        if event.starts_at <= timezone.now():
            raise ValidationError({"tickets": "This event has already started."})
        raise ValidationError({"tickets": "There are not enough seats available."})

    total = event.ticket_price * tickets
    if total > MAX_TOTAL_PRICE:
        raise ValidationError({"tickets": "The requested booking total is too large."})
    return Booking.objects.create(user=user, event=event, tickets=tickets, total_price=total)


@transaction.atomic
def _cancel_and_restore(booking_id, user):
    bookings = Booking.objects.filter(pk=booking_id, user=user)
    upcoming_events = Event.objects.filter(starts_at__gt=Now()).values("pk")
    cancelled = bookings.filter(status=Booking.Status.CONFIRMED, event_id__in=upcoming_events).update(
        status=Booking.Status.CANCELLED
    )
    booking = get_object_or_404(bookings)
    if not cancelled:
        if booking.status == Booking.Status.CANCELLED:
            raise CancellationConflict("This booking has already been cancelled.")
        raise CancellationConflict("Bookings cannot be cancelled once the event starts.")

    restored = Event.objects.filter(
        pk=booking.event_id, seats_available__lte=MAX_SEATS - booking.tickets
    ).update(seats_available=F("seats_available") + booking.tickets)
    if not restored:
        raise CancellationConflict("Returning these tickets would exceed the event's seat limit.")
    return booking
