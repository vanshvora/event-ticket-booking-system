from django.db.models.deletion import ProtectedError
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, status, viewsets
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from .models import Event
from .serializers import AddSeatsSerializer, EventMetadataSerializer, EventSerializer
from .services import add_seats


class EventHasBookings(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "An event with bookings cannot be deleted."


class AddSeatsView(generics.GenericAPIView):
    permission_classes = (IsAdminUser,)
    serializer_class = AddSeatsSerializer

    @extend_schema(responses={200: EventSerializer})
    def post(self, request, event_id):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = add_seats(event_id, serializer.validated_data["seats"])
        return Response(EventSerializer(event).data)


class EventManagementListView(generics.ListAPIView):
    permission_classes = (IsAdminUser,)
    queryset = Event.objects.order_by("starts_at", "pk")
    serializer_class = EventSerializer


class EventViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Event.objects.all()
    serializer_class = EventSerializer
    filterset_class = None

    def get_permissions(self):
        if self.action in {"create", "update", "partial_update", "destroy"}:
            return [IsAdminUser()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action == "partial_update":
            return EventMetadataSerializer
        return super().get_serializer_class()

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == "list":
            return queryset.filter(starts_at__gt=timezone.now()).order_by("starts_at", "pk")
        return queryset

    def perform_destroy(self, instance):
        try:
            super().perform_destroy(instance)
        except ProtectedError as exc:
            raise EventHasBookings() from exc
