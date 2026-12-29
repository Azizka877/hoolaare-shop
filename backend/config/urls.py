"""Routage racine Hoolaare Shop : admin Django + API v1 + Swagger."""
import os

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),

    # API v1 — un include par domaine métier (apps/<domaine>/api/urls.py)
    path("api/v1/auth/", include("apps.accounts.api.urls")),
    path("api/v1/stores/", include("apps.stores.api.urls")),
    path("api/v1/catalog/", include("apps.catalog.api.urls")),
    path("api/v1/orders/", include("apps.orders.api.urls")),
    path("api/v1/payments/", include("apps.payments.api.urls")),
    path("api/v1/shipments/", include("apps.shipments.api.urls")),
    path("api/v1/disputes/", include("apps.disputes.api.urls")),
    path("api/v1/chat/", include("apps.chat.api.urls")),
    path("api/v1/notifications/", include("apps.notifications.api.urls")),

    # Lot 15 — console d'administration (CDC §9, RG-10)
    path("api/v1/admin/", include("apps.adminconsole.api.urls")),

    # Lot 19 — avis vérifiés (CDC §16 « Review », RG-09)
    path("api/v1/catalog/", include("apps.reviews.api.urls")),
]

# --- SEC-007 (audit 2026-12) : OpenAPI/Swagger n'est plus public -------------
# L'inventaire complet des 64 endpoints ne doit pas être servi en production
# sans opt-in. DEBUG (dev) ou EXPOSE_API_DOCS=true le réactivent.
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
