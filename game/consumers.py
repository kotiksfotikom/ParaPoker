import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from game.models import Round
from typing import cast
from asgiref.sync import async_to_sync
from channels.layers import BaseChannelLayer, get_channel_layer


def broadcast_round_event(invite_code: str, event_type: str, data: dict) -> None:
    channel_layer = cast(BaseChannelLayer | None, get_channel_layer())
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        f"round_{invite_code}",
        {
            "type": "round_update",
            "payload": {
                "event": event_type,
                "data": data,
            },
        },
    )


class RoundConsumer(AsyncWebsocketConsumer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.invite_code = None
        self.room_group_name = None

    async def connect(self):
        self.invite_code = self.scope["url_route"]["kwargs"]["invite_code"]
        self.room_group_name = f"round_{self.invite_code}"

        round_exists = await self._round_exists(self.invite_code)
        if not round_exists:
            await self.close()
            return

        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if self.room_group_name:
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    # обробник подій які надсилаються через channel_layer.group_send(..., {"type": "round_update", ...})
    async def round_update(self, event):
        await self.send(text_data=json.dumps(event["payload"]))

    @database_sync_to_async
    def _round_exists(self, invite_code):
        return Round.objects.filter(invite_code=invite_code).exists()
