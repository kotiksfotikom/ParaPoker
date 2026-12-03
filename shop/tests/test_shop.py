import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from game.models import Transaction
from shop.models import ShopItem, UserInventory


User = get_user_model()
pytestmark = pytest.mark.django_db

ITEMS_URL = "/api/shop/items/"
INVENTORY_URL = "/api/shop/inventory/"
EQUIP_URL = "/api/users/me/equip/"
PASSWORD = "Str0ngPass!word"


def buy_url(item):
    return f"/api/shop/items/{item.id}/buy/"


@pytest.fixture
def user():
    return User.objects.create_user("student", "student@example.com", PASSWORD)  # balance = 1000


@pytest.fixture
def client(user):
    api_client = APIClient()
    api_client.force_authenticate(user=user)
    return api_client


@pytest.fixture
def frame():
    return ShopItem.objects.create(
        name="Золота рамка", description="Рамка", category="frame",
        effect_code="gold_frame", price=300,
    )


@pytest.fixture
def title():
    return ShopItem.objects.create(
        name="Провидець", description="Титул", category="title",
        effect_code="", price=200,
    )


@pytest.fixture
def bonus():
    return ShopItem.objects.create(
        name="Страховка 50%", description="Бонус", category="bonus",
        effect_code="insurance_50", price=100,
    )


def test_buy_frame_and_bonus_success(client, user, frame, bonus):
    resp_frame = client.post(buy_url(frame))
    resp_bonus = client.post(buy_url(bonus))

    assert resp_frame.status_code == 201
    assert resp_bonus.status_code == 201

    user.refresh_from_db()
    assert user.balance == 1000 - 300 - 100

    assert UserInventory.objects.filter(user=user, item=frame).count() == 1
    inv_bonus = UserInventory.objects.get(user=user, item=bonus)
    assert inv_bonus.is_used is False

    transactions = Transaction.objects.filter(user=user, type="shop_purchase")
    assert transactions.count() == 2
    assert set(transactions.values_list("amount", flat=True)) == {-300, -100}


def test_buy_not_enough_tokens_returns_400(client, user):
    expensive = ShopItem.objects.create(
        name="Дорога рамка", description="", category="frame",
        effect_code="diamond_frame", price=5000,
    )
    resp = client.post(buy_url(expensive))

    assert resp.status_code == 400
    user.refresh_from_db()
    assert user.balance == 1000
    assert not UserInventory.objects.filter(user=user).exists()
    assert not Transaction.objects.filter(user=user).exists()


def test_cannot_buy_same_cosmetic_twice(client, user, frame):
    assert client.post(buy_url(frame)).status_code == 201
    assert client.post(buy_url(frame)).status_code == 400

    user.refresh_from_db()
    assert user.balance == 700  # списано лише раз
    assert UserInventory.objects.filter(user=user, item=frame).count() == 1


def test_can_buy_bonus_multiple_times(client, user, bonus):
    assert client.post(buy_url(bonus)).status_code == 201
    assert client.post(buy_url(bonus)).status_code == 201
    assert UserInventory.objects.filter(user=user, item=bonus).count() == 2


def test_cannot_buy_unavailable_item(client, frame):
    frame.is_available = False
    frame.save()
    assert client.post(buy_url(frame)).status_code == 404


def test_items_list_filters_by_category_and_hides_unavailable(client, frame, title, bonus):
    ShopItem.objects.create(
        name="Прихована", description="", category="frame",
        effect_code="hidden", price=10, is_available=False,
    )
    resp = client.get(ITEMS_URL, {"category": "frame"})

    assert resp.status_code == 200
    names = [item["name"] for item in resp.data]
    assert names == ["Золота рамка"]


def test_inventory_hides_used_bonuses(client, user, frame, bonus):
    UserInventory.objects.create(user=user, item=frame)
    UserInventory.objects.create(user=user, item=bonus, is_used=True)
    unused = UserInventory.objects.create(user=user, item=bonus, is_used=False)

    resp = client.get(INVENTORY_URL)

    assert resp.status_code == 200
    ids = [entry["id"] for entry in resp.data]
    assert len(ids) == 2
    assert unused.id in ids


def test_equip_not_purchased_frame_returns_400(client, user, frame):
    resp = client.patch(EQUIP_URL, {"frame_id": frame.id}, format="json")

    assert resp.status_code == 400
    assert "frame_id" in resp.data
    user.refresh_from_db()
    assert user.frame is None


def test_equip_purchased_frame_and_unequip(client, user, frame):
    client.post(buy_url(frame))

    resp = client.patch(EQUIP_URL, {"frame_id": frame.id}, format="json")
    assert resp.status_code == 200
    user.refresh_from_db()
    assert user.frame == frame

    resp = client.patch(EQUIP_URL, {"frame_id": None}, format="json")
    assert resp.status_code == 200
    user.refresh_from_db()
    assert user.frame is None


def test_equip_item_in_wrong_category_returns_400(client, user, frame):
    client.post(buy_url(frame))

    resp = client.patch(EQUIP_URL, {"title_id": frame.id}, format="json")

    assert resp.status_code == 400
    assert "title_id" in resp.data
