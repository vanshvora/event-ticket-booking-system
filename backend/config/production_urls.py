from django.http import JsonResponse
from django.urls import path

from config.urls import urlpatterns as application_urls


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [path("healthz", health, name="health"), *application_urls]
