"""Routage racine Hoolaare Shop : admin Django + API v1 + Swagger."""
import os

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),

    path("api/v1/auth/", include("apps.accounts.api.urls")),
    path("api/v1/stores/", include("apps.stores.api.urls")),
    path("api/v1/catalog/", include("apps.catalog.api.urls")),
    path("api/v1/orders/", include("apps.orders.api.urls")),
    path("api/v1/payments/", include("apps.payments.api.urls")),
    path("api/v1/shipments/", include("apps.shipments.api.urls")),
    path("api/v1/disputes/", include("apps.disputes.api.urls")),
    path("api/v1/chat/", include("apps.chat.api.urls")),
    path("api/v1/notifications/", include("apps.notifications.api.urls")),

    path("api/v1/admin/", include("apps.adminconsole.api.urls")),
    path("api/v1/catalog/", include("apps.reviews.api.urls")),
    path("api/v1/favorites/", include("apps.favorites.api.urls")),
    path("api/v1/reports/", include("apps.reports.api.urls")),
    path("api/v1/coupons/", include("apps.coupons.api.urls")),
    path("api/v1/barga/", include("apps.barga.api.urls")),
    path("api/v1/guest/", include("apps.guest.api.urls")),
    path("api/v1/gamification/", include("apps.gamification.api.urls")),
    path("api/v1/whatsapp/", include("apps.whatsapp.api.urls")),
]


if settings.DEBUG or os.environ.get("EXPOSE_API_DOCS", "") == "true":
    urlpatterns += [
        path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
        path(
            "api/v1/docs/",
            SpectacularSwaggerView.as_view(url_name="schema"),
            name="docs",
        ),
    ]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
