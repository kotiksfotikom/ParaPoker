from django.urls import re_path
from game.consumers import RoundConsumer

websocket_urlpatterns = [
    re_path(r"^ws/rounds/(?P<invite_code>[A-Za-z0-9_-]+)/$", RoundConsumer.as_asgi()),
]
