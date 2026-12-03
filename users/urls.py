from django.urls import path
from game.views import UserTransactionListView
from users.views import MeView, PublicProfileView, EquipView, DiscordLinkCodeView, DiscordConnectView

urlpatterns = [
    path("me/", MeView.as_view(), name="users-me"),  # перед username
    path("me/equip/", EquipView.as_view(), name="users-equip"),
    path("<str:username>/", PublicProfileView.as_view(), name="users-profile"),
    path("me/transactions/", UserTransactionListView.as_view(), name="users-me-transactions"),
    path("me/discord-link/", DiscordLinkCodeView.as_view(), name="users-discord-link"),
    path("discord/connect/", DiscordConnectView.as_view(), name="users-discord-connect"),
]
