from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from game.models import Bet, Event, Round
from game.services.discord_notify import notify_event_resolved
from seasons.models import AuditLog, Season
from shop.models import ShopItem
from users.models import UserBan

from datetime import timedelta

User = get_user_model()
pytestmark = pytest.mark.django_db

PASSWORD = "Str0ngPass!word"
BANS_URL = "/api/moderation/bans/"
SEASONS_URL = "/api/moderation/seasons/"
LEADERBOARD_URL = "/api/seasons/leaderboard/"
LINK_CODE_URL = "/api/users/me/discord-link/"
CONNECT_URL = "/api/users/discord/connect/"
ME_URL = "/api/users/me/"
BOT_SECRET_HEADER = {"HTTP_X_BOT_SECRET": "test-secret"}


@pytest.fixture(autouse=True)
def bot_settings(settings):
    settings.DISCORD_BOT_SECRET = "test-secret"
    cache.clear()


@pytest.fixture
def moderator():
    return User.objects.create_user("mod", "mod@example.com", PASSWORD, is_moderator=True)


@pytest.fixture
def player():
    return User.objects.create_user("player", "player@example.com", PASSWORD)


def auth_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def make_event(creator, **extra):
    today = timezone.localdate()
    season = Season.objects.create(
        title="Сезон 1",
        start_date=today,
        end_date=today + timedelta(days=90),
        is_active=True,
    )
    round_ = Round.objects.create(
        season=season, creator=creator, title="Пара", invite_code="ABC123", status="open"
    )
    event = Event.objects.create(round=round_, description="Викладач запізниться?", **extra)
    return season, event


# Доступ модератора

def test_regular_user_cannot_ban(player):
    target = User.objects.create_user("target", "target@example.com", PASSWORD)
    resp = auth_client(player).post(
        BANS_URL, {"user_id": target.id, "reason": "Спам"}, format="json"
    )
    assert resp.status_code == 403
    assert not UserBan.objects.exists()


def test_regular_user_cannot_create_season(player):
    resp = auth_client(player).post(SEASONS_URL, {"title": "Новий"}, format="json")
    assert resp.status_code == 403
    assert not Season.objects.exists()


def test_moderator_creates_ban_and_audit_log(moderator, player):
    resp = auth_client(moderator).post(
        BANS_URL, {"user_id": player.id, "reason": "Спам"}, format="json"
    )
    assert resp.status_code == 201

    ban = UserBan.objects.get(user=player)
    assert ban.banned_by == moderator
    assert ban.is_active is True
    assert AuditLog.objects.filter(actor=moderator, action="ban_user", target_id=ban.id).exists()


def test_moderator_revokes_ban_and_audit_log(moderator, player):
    ban = UserBan.objects.create(user=player, banned_by=moderator, reason="Спам")

    resp = auth_client(moderator).patch(f"/api/moderation/bans/{ban.id}/revoke/")

    assert resp.status_code == 200
    ban.refresh_from_db()
    assert ban.is_active is False
    assert AuditLog.objects.filter(actor=moderator, action="revoke_ban").exists()


def test_moderator_creates_season_and_closes_old_one(moderator):
    today = timezone.localdate()
    old = Season.objects.create(
        title="Старий",
        start_date=today - timedelta(days=30),
        end_date=today + timedelta(days=60),
        is_active=True,
    )

    resp = auth_client(moderator).post(SEASONS_URL, {"title": "Новий"}, format="json")

    assert resp.status_code == 201
    old.refresh_from_db()
    assert old.is_active is False
    assert old.end_date == today
    assert Season.objects.filter(is_active=True).count() == 1
    assert AuditLog.objects.filter(actor=moderator, action="create_season").exists()


def test_moderator_creates_shop_item(moderator):
    resp = auth_client(moderator).post(
        "/api/moderation/shop-items/",
        {"name": "Синя рамка", "description": "Рамка", "category": "frame",
         "effect_code": "blue_frame", "price": 250},
        format="json",
    )
    assert resp.status_code == 201
    assert ShopItem.objects.filter(name="Синя рамка").exists()
    assert AuditLog.objects.filter(actor=moderator, action="create_shop_item").exists()


def test_audit_log_visible_only_to_moderator(moderator, player):
    assert auth_client(player).get("/api/moderation/audit-log/").status_code == 403
    assert auth_client(moderator).get("/api/moderation/audit-log/").status_code == 200


# Лідерборд
def test_leaderboard_order_cosmetics_and_banned_excluded(moderator):
    kaiser = User.objects.create_user("kaiser", "kaiser@example.com", PASSWORD, balance=500)
    vlad = User.objects.create_user("vlad", "vlad@example.com", PASSWORD, balance=3000)
    User.objects.create_user("kttrnn", "kttrnn@example.com", PASSWORD, balance=1500)
    kotiks = User.objects.create_user("kotiksfotikom", "kotiksfotikom@example.com", PASSWORD, balance=9999)
    UserBan.objects.create(user=kotiks, banned_by=moderator, reason="Бан", expires_at=None)

    frame = ShopItem.objects.create(
        name="Золота рамка", description="", category="frame", effect_code="gold_frame", price=300
    )
    vlad.frame = frame
    vlad.save()

    resp = APIClient().get(LEADERBOARD_URL)  # без токена: гість

    assert resp.status_code == 200
    names = [entry["username"] for entry in resp.data]
    # kotiksfotikom має найбільший баланс, але забанений, тому його немає в списку
    # kotiksfotikom має найбільший баланс, але забанений, тому його немає в списку
    # mod має стандартні 1000 жетонів, тому стоїть між kttrnn (1500) і kaiser (500)
    assert names == ["vlad", "kttrnn", "mod", "kaiser"]
    assert resp.data[0]["rank"] == 1
    assert resp.data[0]["frame"]["name"] == "Золота рамка"
    assert resp.data[1]["frame"] is None


def test_leaderboard_by_season_uses_net_winnings(moderator):
    kaiser = User.objects.create_user("kaiser", "kaiser@example.com", PASSWORD)
    vlad = User.objects.create_user("vlad", "vlad@example.com", PASSWORD)
    season, event = make_event(moderator)

    Bet.objects.create(user=kaiser, event=event, prediction=True, bet_amount=100, payout=300, status="won")
    Bet.objects.create(user=vlad, event=event, prediction=True, bet_amount=100, payout=0, status="lost")

    resp = APIClient().get(LEADERBOARD_URL, {"season_id": season.id})

    assert resp.status_code == 200
    assert [entry["username"] for entry in resp.data] == ["kaiser", "vlad"]
    assert resp.data[0]["score"] == 200
    assert resp.data[1]["score"] == -100

# Прив'язка Discord

def test_discord_link_success(player):
    code_resp = auth_client(player).post(LINK_CODE_URL)
    assert code_resp.status_code == 200
    code = code_resp.data["code"]
    assert len(code) == 6
    assert code_resp.data["expires_in"] == 300

    resp = APIClient().post(
        CONNECT_URL, {"code": code, "discord_id": "123456789"}, format="json", **BOT_SECRET_HEADER
    )

    assert resp.status_code == 200
    player.refresh_from_db()
    assert player.discord_id == "123456789"
    assert cache.get(f"discord_link:{code}") is None  # код використано


def test_discord_link_invalid_code_returns_400():
    resp = APIClient().post(
        CONNECT_URL, {"code": "000000", "discord_id": "123"}, format="json", **BOT_SECRET_HEADER
    )
    assert resp.status_code == 400


def test_discord_link_expired_code_returns_400(player):
    code = auth_client(player).post(LINK_CODE_URL).data["code"]
    cache.delete(f"discord_link:{code}")  # імітуємо, що 5 хвилин минуло

    resp = APIClient().post(
        CONNECT_URL, {"code": code, "discord_id": "123"}, format="json", **BOT_SECRET_HEADER
    )
    assert resp.status_code == 400


def test_discord_link_already_used_discord_id_returns_400(player):
    User.objects.create_user("other", "other@example.com", PASSWORD, discord_id="123456789")
    code = auth_client(player).post(LINK_CODE_URL).data["code"]

    resp = APIClient().post(
        CONNECT_URL, {"code": code, "discord_id": "123456789"}, format="json", **BOT_SECRET_HEADER
    )

    assert resp.status_code == 400
    player.refresh_from_db()
    assert player.discord_id is None


def test_discord_connect_without_secret_is_forbidden(player):
    code = auth_client(player).post(LINK_CODE_URL).data["code"]
    resp = APIClient().post(CONNECT_URL, {"code": code, "discord_id": "123"}, format="json")
    assert resp.status_code == 403


def test_bot_headers_authenticate_linked_user(player):
    player.discord_id = "555"
    player.save()

    resp = APIClient().get(ME_URL, HTTP_X_BOT_SECRET="test-secret", HTTP_X_DISCORD_USER_ID="555")

    assert resp.status_code == 200
    assert resp.data["username"] == "player"


def test_bot_headers_with_wrong_secret_rejected(player):
    player.discord_id = "555"
    player.save()

    resp = APIClient().get(ME_URL, HTTP_X_BOT_SECRET="wrong", HTTP_X_DISCORD_USER_ID="555")

    assert resp.status_code == 401


# Сповіщення в Discord (без реальної мережі)

@patch("requests.post")
def test_notify_event_resolved_sends_correct_message(mock_post, settings, moderator):
    settings.DISCORD_WEBHOOK_URL = "https://discord.test/webhook"
    _, event = make_event(moderator, status="happened", pool_happened=300, pool_not_happened=200)

    result = notify_event_resolved(event)

    assert result is True
    assert mock_post.call_count == 1
    assert mock_post.call_args.args[0] == "https://discord.test/webhook"
    content = mock_post.call_args.kwargs["json"]["content"]
    assert event.description in content
    assert "Сталося" in content
    assert "500" in content  # загальний банк 300 + 200


@patch("requests.post")
def test_notify_event_resolved_skips_without_webhook(mock_post, settings, moderator):
    settings.DISCORD_WEBHOOK_URL = ""
    _, event = make_event(moderator, status="happened")

    assert notify_event_resolved(event) is False
    mock_post.assert_not_called()
