from django.conf import settings
from django.db import models


class ShopItem(models.Model):
    class Category(models.TextChoices):
        TITLE = 'title', 'Титул'
        FRAME = 'frame', 'Рамка'
        NAME_COLOR = 'name_color', 'Колір нікнейму'
        BONUS = 'bonus', 'Бонус'

    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=Category.choices)
    effect_code = models.CharField(max_length=50)
    price = models.PositiveIntegerField()
    is_available = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.get_category_display()})"


class UserInventory(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='inventory',
    )
    item = models.ForeignKey(
        ShopItem,
        on_delete=models.CASCADE,
        related_name='owned_by',
    )
    is_used = models.BooleanField(default=False)
    purchased_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} — {self.item.name}"
