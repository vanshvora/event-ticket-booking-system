from django.urls import path

from .views import BookingCancelView, BookingCreateView, BookingHistoryView


app_name = "bookings"

urlpatterns = [
    path("events/<int:event_id>/book", BookingCreateView.as_view(), name="create"),
    path("bookings/me", BookingHistoryView.as_view(), name="history"),
    path("bookings/<int:booking_id>/cancel", BookingCancelView.as_view(), name="cancel"),
]
