from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from shop.models import ShopItem
from users.models import UserBan
from users.serializers import ShopItemSerializer

from seasons.models import AuditLog, Season

User = get_user_model()


class LeaderboardUserSerializer(serializers.ModelSerializer):
    title = ShopItemSerializer(read_only=True)
    frame = ShopItemSerializer(read_only=True)
    name_color = ShopItemSerializer(read_only=True)

    class Meta:
        model = User
        fields = ("username", "balance", "title", "frame", "name_color")
        read_only_fields = fields


class BanCreateSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    reason = serializers.CharField()
    expires_at = serializers.DateTimeField(required=False, allow_null=True)

    def validate_user_id(self, value):
        if not User.objects.filter(id=value).exists():
            raise serializers.ValidationError("Користувача не знайдено.")
        return value

    def validate_expires_at(self, value):
        if value is not None and value <= timezone.now():
            raise serializers.ValidationError("Дата закінчення бану має бути в майбутньому.")
        return value


class BanSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserBan
        fields = ("id", "user", "banned_by", "reason", "expires_at", "is_active", "created_at")
        read_only_fields = fields


class ShopItemCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShopItem
        fields = ("id", "name", "description", "category", "effect_code", "price", "is_available")
        read_only_fields = ("id",)
        extra_kwargs = {"price": {"min_value": 1}}


class SeasonCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)


class SeasonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Season
        fields = ("id", "title", "start_date", "end_date", "is_active")
        read_only_fields = fields


class AuditLogSerializer(serializers.ModelSerializer):
    actor = serializers.StringRelatedField()

    class Meta:
        model = AuditLog
        fields = ("id", "actor", "action", "target_model", "target_id", "details", "created_at")
        read_only_fields = fields
