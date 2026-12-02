from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from game.models import Transaction
from users.models import UserBan
from users.permissions import IsNotBanned

User = get_user_model()
pytestmark = pytest.mark.django_db

REGISTER_URL = "/api/auth/register/"
LOGIN_URL = "/api/auth/login/"
ME_URL = "/api/users/me/"
PASSWORD = "Str0ngPass!word"


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def moderator():
    return User.objects.create_user("mod", "mod@example.com", PASSWORD, is_moderator=True)


class GameActionView(APIView):
    # зразок захищеної ігрової дії: IsAuthenticated + IsNotBanned

    permission_classes = [IsAuthenticated, IsNotBanned]

    def post(self, request):
        return Response({"ok": True})


def call_game_action(user):
    request = APIRequestFactory().post("/fake-game-action/")
    force_authenticate(request, user=user)
    return GameActionView.as_view()(request)


def test_register_success_creates_user_balance_and_bonus_transaction(client):
    resp = client.post(
        REGISTER_URL,
        {"username": "student", "email": "student@example.com", "password": PASSWORD},
        format="json",
    )
    assert resp.status_code == 201
    assert "password" not in resp.data

    user = User.objects.get(username="student")
    assert user.balance == 1000
    assert user.check_password(PASSWORD)
    assert user.password != PASSWORD  # пароль захешовано

    tx = Transaction.objects.get(user=user)
    assert tx.type == "initial_bonus"
    assert tx.amount == 1000


def test_login_returns_access_and_refresh(client):
    User.objects.create_user("student", "student@example.com", PASSWORD)
    resp = client.post(LOGIN_URL, {"username": "student", "password": PASSWORD}, format="json")
    assert resp.status_code == 200
    assert "access" in resp.data and "refresh" in resp.data


def test_register_duplicate_email_returns_400(client):
    User.objects.create_user("first", "dup@example.com", PASSWORD)
    resp = client.post(
        REGISTER_URL,
        {"username": "second", "email": "DUP@example.com", "password": PASSWORD},
        format="json",
    )
    assert resp.status_code == 400
    assert "email" in resp.data
    assert User.objects.filter(email__iexact="dup@example.com").count() == 1


def test_me_without_token_returns_401(client):
    assert client.get(ME_URL).status_code == 401


def test_banned_user_gets_403_on_protected_endpoint(moderator):
    user = User.objects.create_user("troll", "troll@example.com", PASSWORD)
    UserBan.objects.create(
        user=user, banned_by=moderator, reason="Спам", is_active=True, expires_at=None
    )
    assert call_game_action(user).status_code == 403


def test_expired_or_inactive_ban_does_not_block(moderator):
    user = User.objects.create_user("ok", "ok@example.com", PASSWORD)
    UserBan.objects.create(
        user=user, banned_by=moderator, reason="Минув",
        is_active=True, expires_at=timezone.now() - timedelta(hours=1),
    )
    UserBan.objects.create(
        user=user, banned_by=moderator, reason="Знято", is_active=False, expires_at=None
    )
    assert call_game_action(user).status_code == 200


def test_temporary_active_ban_blocks(moderator):
    user = User.objects.create_user("temp", "temp@example.com", PASSWORD)
    UserBan.objects.create(
        user=user, banned_by=moderator, reason="Флуд",
        is_active=True, expires_at=timezone.now() + timedelta(days=1),
    )
    assert call_game_action(user).status_code == 403


def test_me_returns_profile_for_authenticated_user(client):
    User.objects.create_user("student", "student@example.com", PASSWORD)
    token = client.post(LOGIN_URL, {"username": "student", "password": PASSWORD}, format="json").data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    resp = client.get(ME_URL)
    assert resp.status_code == 200
    assert resp.data["balance"] == 1000  # default з моделі User
    assert resp.data["is_banned"] is False
    assert resp.data["is_moderator"] is False
    assert resp.data["title"] is None


def test_public_profile_shows_stats_without_private_data(client):
    User.objects.create_user("student", "student@example.com", PASSWORD)
    resp = client.get("/api/users/student/")
    assert resp.status_code == 200
    assert resp.data["username"] == "student"
    assert "email" not in resp.data and "balance" not in resp.data
    assert resp.data["stats"]["win_rate"] == 0.0
