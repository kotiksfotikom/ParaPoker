from django.urls import path
from shop.views import BuyItemView, InventoryView, ItemListView

urlpatterns = [
    path("items/", ItemListView.as_view(), name="shop-items"),
    path("items/<int:pk>/buy/", BuyItemView.as_view(), name="shop-buy"),
    path("inventory/", InventoryView.as_view(), name="shop-inventory"),
]
