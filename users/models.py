from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    email = models.EmailField(unique=True)
    balance = models.IntegerField(default=1000)
    is_moderator = models.BooleanField(default=False)
    title = models.ForeignKey(
        'shop.ShopItem',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users_with_title',
    )
    frame = models.ForeignKey(
        'shop.ShopItem',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users_with_frame',
    )
    name_color = models.ForeignKey(
        'shop.ShopItem',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users_with_color',
    )
    discord_id = models.CharField(max_length=32, unique=True, null=True, blank=True)

    def get_active_ban(self):
        return (
            self.bans.filter(is_active=True)
            .filter(models.Q(expires_at__isnull=True) | models.Q(expires_at__gt=timezone.now()))
            .first()
        )

    def __str__(self):
        return self.username


class UserBan(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bans',
    )
    banned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='issued_bans',
    )
    reason = models.TextField()
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Ban: {self.user} (active={self.is_active})"
