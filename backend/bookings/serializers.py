from rest_framework import serializers

from events.serializers import PositiveWholeNumberField

from .models import Booking


class BookingRequestSerializer(serializers.Serializer):
    tickets = PositiveWholeNumberField()


class BookingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Booking
        fields = ("id", "event", "tickets", "total_price", "booked_at", "status")
        read_only_fields = fields


class BookingHistorySerializer(BookingSerializer):
    event_name = serializers.CharField(source="event.name", read_only=True)
    event_starts_at = serializers.DateTimeField(source="event.starts_at", read_only=True)

    class Meta(BookingSerializer.Meta):
        fields = BookingSerializer.Meta.fields + ("event_name", "event_starts_at")
