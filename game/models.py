from django.conf import settings
from django.db import models


class Round(models.Model):
    class Status(models.TextChoices):
        OPEN = 'open', 'Відкритий'
        LOCKED = 'locked', 'Закритий'
        FINISHED = 'finished', 'Завершений'

    season = models.ForeignKey(
        'seasons.Season',
        on_delete=models.CASCADE,
        related_name='rounds',
    )
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_rounds',
    )
    title = models.CharField(max_length=150)
    invite_code = models.CharField(max_length=6, unique=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} ({self.invite_code})"


class Event(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Очікує результату'
        HAPPENED = 'happened', 'Відбулася'
        NOT_HAPPENED = 'not_happened', 'Не відбулася'
        CANCELLED = 'cancelled', 'Скасована'

    round = models.ForeignKey(
        Round,
        on_delete=models.CASCADE,
        related_name='events',
    )
    description = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    pool_happened = models.PositiveIntegerField(default=0)
    pool_not_happened = models.PositiveIntegerField(default=0)
    resolved_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Event #{self.id}: {self.description[:40]}"


class Bet(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Активна'
        WON = 'won', 'Виграла'
        LOST = 'lost', 'Програла'
        REFUNDED = 'refunded', 'Повернена'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bets',
    )
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name='bets',
    )
    prediction = models.BooleanField()
    bet_amount = models.PositiveIntegerField()
    bonus = models.ForeignKey(
        'shop.UserInventory',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='applied_bets',
    )
    payout = models.IntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'event')

    def __str__(self):
        return f"{self.user} -> Event #{self.event_id} ({self.bet_amount})"


class Transaction(models.Model):
    class Type(models.TextChoices):
        BET = 'bet', 'Ставка'
        WIN = 'win', 'Виграш'
        REFUND = 'refund', 'Повернення'
        SHOP_PURCHASE = 'shop_purchase', 'Покупка в магазині'
        INITIAL_BONUS = 'initial_bonus', 'Стартовий бонус'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='transactions',
    )
    amount = models.IntegerField()
    type = models.CharField(
        max_length=20,
        choices=Type.choices,
    )
    reference_id = models.IntegerField(null=True, blank=True)
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        sign = '+' if self.amount > 0 else ''
        return f"{self.user}: {sign}{self.amount} ({self.type})"
