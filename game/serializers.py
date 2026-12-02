from rest_framework import serializers
from game.models import Round, Event, Bet, Transaction
from shop.models import UserInventory


class EventSerializer(serializers.ModelSerializer):
    odds_happened = serializers.SerializerMethodField()
    odds_not_happened = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            'id',
            'round',
            'description',
            'status',
            'pool_happened',
            'pool_not_happened',
            'odds_happened',
            'odds_not_happened',
            'resolved_at',
        ]
        read_only_fields = [
            'id',
            'round',
            'status',
            'pool_happened',
            'pool_not_happened',
            'resolved_at',
        ]

    def get_odds_happened(self, obj):
        total = obj.pool_happened + obj.pool_not_happened
        if obj.pool_happened == 0 or total == 0:
            return 1.0
        return round(total / obj.pool_happened, 2)

    def get_odds_not_happened(self, obj):
        total = obj.pool_happened + obj.pool_not_happened
        if obj.pool_not_happened == 0 or total == 0:
            return 1.0
        return round(total / obj.pool_not_happened, 2)


class RoundListCreateSerializer(serializers.ModelSerializer):
    creator_username = serializers.CharField(source='creator.username', read_only=True)

    class Meta:
        model = Round
        fields = [
            'id',
            'season',
            'creator',
            'creator_username',
            'title',
            'invite_code',
            'status',
            'created_at',
        ]
        read_only_fields = [
            'id',
            'season',
            'creator',
            'invite_code',
            'status',
            'created_at',
        ]


class RoundDetailSerializer(serializers.ModelSerializer):
    creator_username = serializers.CharField(source='creator.username', read_only=True)
    events = EventSerializer(many=True, read_only=True)

    class Meta:
        model = Round
        fields = [
            'id',
            'season',
            'creator',
            'creator_username',
            'title',
            'invite_code',
            'status',
            'created_at',
            'events',
        ]


class RoundStatusUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Round
        fields = ['id', 'status']

    def validate_status(self, value):
        if self.instance.status == Round.Status.FINISHED:
            raise serializers.ValidationError("Завершений раунд не можна змінювати.")
        if self.instance.status == Round.Status.OPEN and value != Round.Status.LOCKED:
            raise serializers.ValidationError("Відкритий раунд можна перевести лише в статус 'locked'.")
        return value


class BetCreateSerializer(serializers.ModelSerializer):
    bonus = serializers.PrimaryKeyRelatedField(
        queryset=UserInventory.objects.select_related('item'),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Bet
        fields = [
            'id',
            'user',
            'event',
            'prediction',
            'bet_amount',
            'bonus',
            'payout',
            'status',
            'created_at',
        ]
        read_only_fields = ['id', 'user', 'event', 'payout', 'status', 'created_at']

    def validate_bet_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Сума ставки має бути більшою за 0.")
        return value


class EventResolveSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(
        choices=[
            Event.Status.HAPPENED,
            Event.Status.NOT_HAPPENED,
            Event.Status.CANCELLED,
        ]
    )


class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = [
            'id',
            'amount',
            'type',
            'reference_id',
            'description',
            'created_at',
        ]
        read_only_fields = fields


