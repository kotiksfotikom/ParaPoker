from django.urls import path
from game.views import UserTransactionListView
from users.views import MeView, PublicProfileView, EquipView

urlpatterns = [
    path("me/", MeView.as_view(), name="users-me"),  # перед username
    path("me/equip/", EquipView.as_view(), name="users-equip"),
    path("<str:username>/", PublicProfileView.as_view(), name="users-profile"),
    path("me/transactions/", UserTransactionListView.as_view(), name="users-me-transactions"),
]
