from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("api/auth/", include("users.urls_auth")),
    path("api/users/", include("users.urls")),
    path('admin/', admin.site.urls),
    path('api/', include('game.urls')),
    path("api/shop/", include("shop.urls")),
]
