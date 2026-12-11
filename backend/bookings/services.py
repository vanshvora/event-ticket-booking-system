import sqlite3
from decimal import Decimal
from time import sleep

from django.db import OperationalError, transaction
from django.db.models import F
from django.db.models.functions import Now
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from events.models import Event

from .models import Booking


MAX_TOTAL_PRICE = Decimal("9999999999999.99")


def book_tickets(event_id, user, tickets):
    for attempt in range(5):
        try:
            return _reserve_and_record(event_id, user, tickets)
        except OperationalError as exc:
            code = getattr(exc.__cause__, "sqlite_errorcode", 0)
            locked = code & 0xFF in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED}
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
