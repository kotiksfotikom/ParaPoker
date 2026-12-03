from datetime import date, timedelta

import pytest
from asgiref.sync import sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from config.asgi import application
from game.models import Event, Round
from seasons.models import Season

User = get_user_model()


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_round_ws_receives_pool_update_on_bet():
    # підготовка тестових користувачів, активного сезону, раунду та події
    creator = await User.objects.acreate_user(
        username="host", email="host@example.com", password="Password123!", balance=1000
    )
    bettor = await User.objects.acreate_user(
        username="player", email="player@example.com", password="Password123!", balance=1000
    )
    today = date.today()
    season = await Season.objects.acreate(
        title="S1",
        start_date=today,
        end_date=today + timedelta(days=30),
        is_active=True,
    )
    round_obj = await Round.objects.acreate(
        title="Лекція з матаналізу",
        creator=creator,
        season=season,
        invite_code="ABC123",
    )
    event = await Event.objects.acreate(
        round=round_obj,
        description="Викладач скаже «очевидно»",
    )

    # маршрутизація ASGI та життєвий цикл підключення, валідний код приймається у групу раунду
    communicator = WebsocketCommunicator(application, f"/ws/rounds/{round_obj.invite_code}/")
    connected, _ = await communicator.connect()
    assert connected is True

    # зв'язка REST API -> Channel Layer -> WebSocket, ставка через HTTP надсилає оновлення в сокет кімнати
    def place_bet():
        client = APIClient()
        client.force_authenticate(user=bettor)
        return client.post(
            f"/api/events/{event.id}/bets/",
            {"prediction": True, "bet_amount": 200},
            format="json",
        )

    response = await sync_to_async(place_bet)()
    assert response.status_code == 201

    # актуальність даних, у сокет прилітає вже оновлений пул після запису в БД
    message = await communicator.receive_json_from()
    assert message["event"] == "bet_placed"
    assert message["data"]["id"] == event.id
    assert message["data"]["pool_happened"] == 200

    await communicator.disconnect()


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_round_ws_rejects_unknown_invite_code():
    # валідація кімнати, підключення до неіснуючого invite_code одразу відхиляється
    communicator = WebsocketCommunicator(application, "/ws/rounds/FAKE99/")
    connected, _ = await communicator.connect()
    assert connected is False


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_round_ws_receives_event_created_and_resolved():
    # підготовка раунду та підключення клієнта до кімнати
    creator = await User.objects.acreate_user(
        username="host2", email="host2@example.com", password="Password123!", balance=1000
    )
    today = date.today()
    season = await Season.objects.acreate(
        title="S2",
        start_date=today,
        end_date=today + timedelta(days=30),
        is_active=True,
    )
    round_obj = await Round.objects.acreate(
        title="Пара з дискретки",
        creator=creator,
        season=season,
        invite_code="EVT777",
    )

    communicator = WebsocketCommunicator(application, f"/ws/rounds/{round_obj.invite_code}/")
    connected, _ = await communicator.connect()
    assert connected is True

    # створення події через POST /events/ надсилає сповіщення event_created усім у кімнаті
    def create_event():
        client = APIClient()
        client.force_authenticate(user=creator)
        return client.post(
            f"/api/rounds/{round_obj.id}/events/",
            {"description": "Буде перекличка"},
            format="json",
        )

    create_resp = await sync_to_async(create_event)()
    assert create_resp.status_code == 201
    event_id = create_resp.data["id"]

    created_msg = await communicator.receive_json_from()
    assert created_msg["event"] == "event_created"
    assert created_msg["data"]["id"] == event_id

    # завершення події через POST /resolve/ надсилає фінальний результат event_resolved
    def resolve_event():
        client = APIClient()
        client.force_authenticate(user=creator)
        return client.post(
            f"/api/events/{event_id}/resolve/",
            {"outcome": Event.Status.HAPPENED},
            format="json",
        )

    resolve_resp = await sync_to_async(resolve_event)()
    assert resolve_resp.status_code == 200

    resolved_msg = await communicator.receive_json_from()
    assert resolved_msg["event"] == "event_resolved"
    assert resolved_msg["data"]["id"] == event_id
    assert resolved_msg["data"]["status"] == Event.Status.HAPPENED

    await communicator.disconnect()


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_round_ws_room_isolation():
    # створення двох незалежних раундів для перевірки ізоляції груп
    creator = await User.objects.acreate_user(
        username="host3", email="host3@example.com", password="Password123!", balance=1000
    )
    today = date.today()
    season = await Season.objects.acreate(
        title="S3",
        start_date=today,
        end_date=today + timedelta(days=30),
        is_active=True,
    )
    round_a = await Round.objects.acreate(
        title="Раунд А", creator=creator, season=season, invite_code="ROOM_A"
    )
    round_b = await Round.objects.acreate(
        title="Раунд Б", creator=creator, season=season, invite_code="ROOM_B"
    )

    # підключення двох клієнтів у різні кімнати
    comm_a = WebsocketCommunicator(application, f"/ws/rounds/{round_a.invite_code}/")
    comm_b = WebsocketCommunicator(application, f"/ws/rounds/{round_b.invite_code}/")
    assert (await comm_a.connect())[0] is True
    assert (await comm_b.connect())[0] is True

    # подія в раунді А приходить тільки в сокет А, а в кімнаті Б залишається тиша
    def create_event_in_a():
        client = APIClient()
        client.force_authenticate(user=creator)
        return client.post(
            f"/api/rounds/{round_a.id}/events/",
            {"description": "Тільки для кімнати А"},
            format="json",
        )

    resp = await sync_to_async(create_event_in_a)()
    assert resp.status_code == 201

    msg_a = await comm_a.receive_json_from()
    assert msg_a["event"] == "event_created"
    assert await comm_b.receive_nothing() is True

    await comm_a.disconnect()
    await comm_b.disconnect()
