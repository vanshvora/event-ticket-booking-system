from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Event(models.Model):
    event_code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=200)
    venue = models.CharField(max_length=200)
    category = models.CharField(max_length=80)
    starts_at = models.DateTimeField(db_index=True)
    ticket_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    seats_available = models.PositiveIntegerField()

    def __str__(self):
        return self.name
