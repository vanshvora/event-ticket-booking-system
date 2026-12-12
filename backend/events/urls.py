from django.urls import path

from .filters import EventFilter
from .views import AddSeatsView, EventManagementListView, EventViewSet


app_name = "events"

urlpatterns = [
    path("events", EventViewSet.as_view({"get": "list", "post": "create"}), name="list"),
    path("events/manage", EventManagementListView.as_view(), name="manage"),
    path("events/<int:event_id>/add-seats", AddSeatsView.as_view(), name="add-seats"),
    path(
        "events/search",
        EventViewSet.as_view({"get": "list"}, filterset_class=EventFilter),
        name="search",
    ),
    path(
        "events/<int:pk>",
        EventViewSet.as_view({
            "get": "retrieve", "put": "update", "patch": "partial_update", "delete": "destroy",
        }),
        name="detail",
    ),
]
