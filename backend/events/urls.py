from django.urls import path

from .filters import EventFilter
from .views import AddSeatsView, EventViewSet


app_name = "events"

urlpatterns = [
    path("events", EventViewSet.as_view({"get": "list", "post": "create"}), name="list"),
    path("events/<int:event_id>/add-seats", AddSeatsView.as_view(), name="add-seats"),
    path(
        "events/search",
        EventViewSet.as_view({"get": "list"}, filterset_class=EventFilter),
        name="search",
    ),
    path(
        "events/<int:pk>",
        EventViewSet.as_view({"put": "update", "delete": "destroy"}),
        name="detail",
    ),
]
