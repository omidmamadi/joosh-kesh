from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/auth/", include("apps.users.urls")),
    path("api/v1/menu/", include("apps.menu.urls")),
    path("api/v1/orders/", include("apps.orders.urls")),
    # Phase 4+ will add:
    path("api/v1/payments/", include("apps.payments.urls")),
    # path("api/v1/inventory/", include("apps.inventory.urls")),
    # path("api/v1/analytics/", include("apps.analytics.urls")),
]

# Serve uploaded media files locally during development.
# In production, Nginx (or your PaaS static hosting) serves /media/ directly
# — Django never handles these requests in production.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
