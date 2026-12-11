from django.db import IntegrityError, transaction
from rest_framework import serializers

from .models import Event
from .services import MAX_SEATS


class PositiveWholeNumberField(serializers.IntegerField):
    def __init__(self, **kwargs):
        super().__init__(min_value=1, max_value=MAX_SEATS, **kwargs)

    def to_internal_value(self, data):
        if type(data) is not int:
            self.fail("invalid")
        return super().to_internal_value(data)


class AddSeatsSerializer(serializers.Serializer):
    seats = PositiveWholeNumberField()


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = (
            "id",
            "event_code",
            "name",
            "venue",
            "category",
            "starts_at",
            "ticket_price",
            "seats_available",
        )

    def save(self, **kwargs):
        try:
            with transaction.atomic():
                return super().save(**kwargs)
        except IntegrityError as exc:
            # Another request may claim the code after serializer validation.
            duplicates = Event.objects.filter(event_code=self.validated_data["event_code"])
            if self.instance is not None:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                raise serializers.ValidationError(
                    {"event_code": "An event with this event code already exists."},
                    code="unique",
                ) from exc
            raise
