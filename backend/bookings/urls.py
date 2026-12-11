from django.urls import path

from .views import BookingCreateView


app_name = "bookings"

urlpatterns = [
    path("events/<int:event_id>/book", BookingCreateView.as_view(), name="create"),
]
