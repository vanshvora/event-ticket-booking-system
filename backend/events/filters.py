from django_filters import rest_framework as filters

from .models import Event


class EventFilter(filters.FilterSet):
    name = filters.CharFilter(lookup_expr="icontains")
    venue = filters.CharFilter(lookup_expr="icontains")
    category = filters.CharFilter(lookup_expr="iexact")
    date_from = filters.DateFilter(field_name="starts_at", lookup_expr="date__gte")
    date_to = filters.DateFilter(field_name="starts_at", lookup_expr="date__lte")
    min_price = filters.NumberFilter(field_name="ticket_price", lookup_expr="gte")
    max_price = filters.NumberFilter(field_name="ticket_price", lookup_expr="lte")

    class Meta:
        model = Event
        fields = ()
