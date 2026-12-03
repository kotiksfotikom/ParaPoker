# заповнює тестовими даними, запуск python manage.py seed_data

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from game.models import Event, Round, Transaction
from seasons.models import Season
from shop.models import ShopItem

User = get_user_model()

SHOP_ITEMS = [
    {"name": "67", "description": "Титул для тих, хто жоско шарить за меми",
     "category": "title", "effect_code": "title_67", "price": 67},
    {"name": "Реально крутий", "description": "Титул для крутих (можливо) людей",
     "category": "title", "effect_code": "title_cool", "price": 500},
    {"name": "АВІС", "description": "Титул для АВІС",
     "category": "title", "effect_code": "title_AVIC", "price": 100},
    {"name": "ПМ", "description": "Титул для ПМ",
     "category": "title", "effect_code": "title_AM", "price": 1500},
    {"name": "ТРУШНИЙ ЧАТ ФІ", "description": "Титул для трушних фішників",
     "category": "title", "effect_code": "title_true_chat", "price": 1000},
    {"name": "VIP", "description": "Титул для VIP гостей",
     "category": "title", "effect_code": "title_VIP", "price": 2000},
    {"name": "God", "description": "Титул для божественних гемблерів",
     "category": "title", "effect_code": "title_GOD", "price": 10000},

    {"name": "Золота рамка", "description": "Золота рамка профілю",
     "category": "frame", "effect_code": "gold_frame", "price": 3000},
    {"name": "Дерев'яна рамка", "description": "Дерев'яна рамка профілю",
     "category": "frame", "effect_code": "wooden_frame", "price": 200},
    {"name": "Бронзова рамка", "description": "Бронзова рамка профілю",
     "category": "frame", "effect_code": "bronze_frame", "price": 1000},
    {"name": "Срібна рамка", "description": "Срібна рамка профілю",
     "category": "frame", "effect_code": "silver_frame", "price": 1500},

    {"name": "Червоний нік", "description": "Червоний колір нікнейму",
     "category": "name_color", "effect_code": "red_name", "price": 150},
    {"name": "Синій нік", "description": "Синій колір нікнейму",
     "category": "name_color", "effect_code": "blue_name", "price": 300},
    {"name": "Зелений нік", "description": "Зелений колір нікнейму",
     "category": "name_color", "effect_code": "green_name", "price": 500},
    {"name": "ЛГБ нік", "description": "Нік прапору ЛГБ",
     "category": "name_color", "effect_code": "rainbow_name", "price": 1000},
    {"name": "Золотий нік", "description": "Золотий колір нікнейму",
     "category": "name_color", "effect_code": "gold_name", "price": 3000},

    {"name": "Страховка 50%", "description": "Повертає половину ставки при програші",
     "category": "bonus", "effect_code": "insurance_50", "price": 200},
    {"name": "Подвійний виграш", "description": "Вдвічі більший виграш",
     "category": "bonus", "effect_code": "double_win", "price": 200},
]


class Command(BaseCommand):
    help = "Наповнює БД тестовими даними"

    def make_user(self, username, password, **extra):
        user = User.objects.filter(username=username).first()
        if user is not None:
            return user
        user = User.objects.create_user(
            username=username, email=f"{username}@example.com", password=password, **extra
        )
        Transaction.objects.create(
            user=user, amount=user.balance, type="initial_bonus",
            description="Стартовий бонус за реєстрацію",
        )
        return user

    def handle(self, *args, **options):
        moderator = self.make_user(
            "admin", "admin1234", is_moderator=True, is_staff=True, is_superuser=True
        )
        self.make_user("player1", "player1234")
        self.make_user("player2", "player1234")

        season = Season.objects.create(
                title="Сезон 1",
                start_date=timezone.now(),
                end_date=timezone.now() + timedelta(days=90),
                is_active=True,
            )

        for item in SHOP_ITEMS:
            ShopItem.objects.get_or_create(
                name=item["name"],
                defaults={
                    "description": item["description"],
                    "category": item["category"],
                    "effect_code": item["effect_code"],
                    "price": item["price"],
                },
            )

        round_, created = Round.objects.get_or_create(
            invite_code="DEMO01",
            defaults={"season": season, "creator": moderator, "title": "Тестова пара", "status": "open"},
        )
        if created:
            Event.objects.create(round=round_, description="Викладач запізниться більше ніж на 5 хвилин")
            Event.objects.create(round=round_, description="Хтось засне на парі")

        self.stdout.write(self.style.SUCCESS("Тестові дані створено."))
