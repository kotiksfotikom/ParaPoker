from django.urls import path

from .views import (
    AuditLogView, BanCreateView, BanRevokeView, SeasonCreateView, ShopItemCreateView,
)

urlpatterns = [
    path("bans/", BanCreateView.as_view(), name="mod-ban-create"),
    path("bans/<int:pk>/revoke/", BanRevokeView.as_view(), name="mod-ban-revoke"),
    path("shop-items/", ShopItemCreateView.as_view(), name="mod-shop-item-create"),
    path("seasons/", SeasonCreateView.as_view(), name="mod-season-create"),
    path("audit-log/", AuditLogView.as_view(), name="mod-audit-log"),
]
