from django.db.models import F
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from .models import Event


MAX_SEATS = 2_147_483_647


def add_seats(event_id, seats):
    events = Event.objects.filter(pk=event_id)
    updated = events.filter(seats_available__lte=MAX_SEATS - seats).update(
        seats_available=F("seats_available") + seats
    )
    event = get_object_or_404(events)
    if not updated:
        raise ValidationError({"seats": f"Total available seats cannot exceed {MAX_SEATS}."})
    return event
