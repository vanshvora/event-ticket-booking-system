from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.response import Response

from .models import Booking
from .serializers import BookingHistorySerializer, BookingRequestSerializer, BookingSerializer
from .services import book_tickets, cancel_booking


class BookingCreateView(generics.GenericAPIView):
    serializer_class = BookingRequestSerializer

    @extend_schema(responses={201: BookingSerializer})
    def post(self, request, event_id):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = book_tickets(event_id, request.user, serializer.validated_data["tickets"])
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class BookingHistoryView(generics.ListAPIView):
    serializer_class = BookingHistorySerializer

    def get_queryset(self):
        if not self.request.user.is_authenticated:
            return Booking.objects.none()
        return (
            Booking.objects.filter(user=self.request.user)
            .select_related("event")
            .order_by("-booked_at", "-pk")
        )


class BookingCancelView(generics.GenericAPIView):
    serializer_class = BookingSerializer

    @extend_schema(request=None, responses={200: BookingSerializer})
    def post(self, request, booking_id):
        booking = cancel_booking(booking_id, request.user)
        return Response(self.get_serializer(booking).data)
