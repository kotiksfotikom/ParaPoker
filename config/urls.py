from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.views.generic import TemplateView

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
    path("", TemplateView.as_view(template_name="lobby.html")),
    path("login/", TemplateView.as_view(template_name="login.html")),
    path("shop/", TemplateView.as_view(template_name="shop.html")),
    path("profile/", TemplateView.as_view(template_name="profile.html")),
    path("leaderboard/", TemplateView.as_view(template_name="leaderboard.html")),
    path("moderation/", TemplateView.as_view(template_name="moderation.html")),
    path("rounds/<str:code>/", TemplateView.as_view(template_name="room.html")),
]

urlpatterns += staticfiles_urlpatterns()
