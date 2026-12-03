from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from game.models import Bet, Transaction
from shop.models import ShopItem, UserInventory

from .models import UserBan

User = get_user_model()

INITIAL_BALANCE = 1000


class RegisterSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        max_length=150,
        validators=[UniqueValidator(
            queryset=User.objects.all(), lookup="iexact",
            message="Користувач з таким username вже існує.",
        )],
    )
    email = serializers.EmailField(
        validators=[UniqueValidator(
            queryset=User.objects.all(), lookup="iexact",
            message="Користувач з таким email вже існує.",
        )],
    )
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ("id", "username", "email", "password", "balance")
        read_only_fields = ("id", "balance")

    def validate(self, attrs):
        candidate = User(username=attrs.get("username", ""), email=attrs.get("email", ""))
        try:
            validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
            balance=INITIAL_BALANCE,
        )
        Transaction.objects.create(
            user=user,
            amount=INITIAL_BALANCE,
            type="initial_bonus",
            description="Стартовий бонус за реєстрацію",
        )
        return user


class ShopItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShopItem
        fields = ("id", "name", "description", "category", "effect_code")


class MeSerializer(serializers.ModelSerializer): # для перегляду власного профілю
    title = ShopItemSerializer(read_only=True)
    frame = ShopItemSerializer(read_only=True)
    name_color = ShopItemSerializer(read_only=True)
    is_banned = serializers.SerializerMethodField()
    ban = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id", "username", "email", "balance", "is_moderator",
            "is_banned", "ban", "title", "frame", "name_color", "date_joined",
        )
        read_only_fields = fields

    def _get_ban_cached(self, obj):
        if not hasattr(self, "_cached_ban"):
            self._cached_ban = obj.get_active_ban()
        return self._cached_ban

    def get_is_banned(self, obj):
        return self._get_ban_cached(obj) is not None

    def get_ban(self, obj):
        ban = self._get_ban_cached(obj)
        if ban is None:
            return None
        return {"reason": ban.reason, "expires_at": ban.expires_at}


class PublicProfileSerializer(serializers.ModelSerializer):
    title = ShopItemSerializer(read_only=True)
    frame = ShopItemSerializer(read_only=True)
    name_color = ShopItemSerializer(read_only=True)
    stats = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("username", "date_joined", "title", "frame", "name_color", "stats")
        read_only_fields = fields

    def get_stats(self, obj):
        agg = Bet.objects.filter(user=obj).aggregate(
            total=Count("id"),
            wins=Count("id", filter=Q(status="won")),
            losses=Count("id", filter=Q(status="lost")),
        )
        resolved = agg["wins"] + agg["losses"]  # скасовані й активні в вінрейт не йдуть
        return {
            "total_bets": agg["total"],
            "wins": agg["wins"],
            "losses": agg["losses"],
            "win_rate": round(agg["wins"] / resolved * 100, 1) if resolved else 0.0,
        }

class EquipSerializer(serializers.Serializer):
    # надсилати id для екіпірування, id null для того, щоб зняти те що equipped

    title_id = serializers.IntegerField(required=False, allow_null=True)
    frame_id = serializers.IntegerField(required=False, allow_null=True)
    name_color_id = serializers.IntegerField(required=False, allow_null=True)

    # мапінг полів запиту на відповідні категорії предметів у ShopItem
    FIELD_TO_CATEGORY = {
        "title_id": "title",
        "frame_id": "frame",
        "name_color_id": "name_color",
    }

    def validate(self, attrs):
        user = self.context["request"].user
        items = {}

        for field, category in self.FIELD_TO_CATEGORY.items():
            if field not in attrs:
                continue  # поле не передали (PATCH) - залишаємо слот без змін

            item_id = attrs[field]
            if item_id is None:
                items[category] = None  # зняти предмет
                continue

            entry = UserInventory.objects.filter(user=user, item_id=item_id).select_related("item").first()
            if entry is None:
                raise serializers.ValidationError({field: "Ви не купили цей предмет."})
            if entry.item.category != category:
                raise serializers.ValidationError({field: f"Цей предмет не належить до категорії '{category}'."})

            items[category] = entry.item

        attrs["items"] = items
        return attrs
