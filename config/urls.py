from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("api/auth/", include("users.urls_auth")),
    path("api/users/", include("users.urls")),
    path('admin/', admin.site.urls),
    path('api/', include('game.urls')),
    path("api/shop/", include("shop.urls")),
    path("api/seasons/", include("seasons.urls")),
    path("api/moderation/", include("seasons.urls_moderation")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]
