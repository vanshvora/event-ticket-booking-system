from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.response import Response

from .serializers import BookingRequestSerializer, BookingSerializer
from .services import book_tickets


class BookingCreateView(generics.GenericAPIView):
    serializer_class = BookingRequestSerializer

    @extend_schema(responses={201: BookingSerializer})
    def post(self, request, event_id):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = book_tickets(event_id, request.user, serializer.validated_data["tickets"])
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)
