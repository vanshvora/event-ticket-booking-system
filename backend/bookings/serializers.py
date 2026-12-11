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
