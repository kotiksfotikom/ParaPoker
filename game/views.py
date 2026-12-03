import random
import string
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView


from game.services.discord_notify import notify_event_resolved
from game.consumers import broadcast_round_event
from seasons.models import Season
from shop.models import UserInventory
from game.models import Round, Event, Bet, Transaction
from users.permissions import IsNotBanned, IsRoundCreator
from game.serializers import (
    RoundListCreateSerializer,
    RoundDetailSerializer,
    RoundStatusUpdateSerializer,
    EventSerializer,
    BetCreateSerializer,
    EventResolveSerializer,
    TransactionSerializer,
)


def generate_invite_code(length=6):
    chars = string.ascii_uppercase + string.digits
    while True:
        code = ''.join(random.choices(chars, k=length))
        if not Round.objects.filter(invite_code=code).exists():
            return code


@extend_schema_view(
    get=extend_schema(tags=["rounds"], summary="Список усіх раундів"),
    post=extend_schema(tags=["rounds"], summary="Створити новий раунд (автор стає ведучим)"),
)
class RoundListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated, IsNotBanned]
    queryset = Round.objects.select_related('creator', 'season').order_by('-created_at')
    serializer_class = RoundListCreateSerializer

    def perform_create(self, serializer):
        active_season = Season.objects.filter(is_active=True).first()
        if not active_season:
            raise ValidationError({"detail": "Немає активного сезону для створення раунду."})

        serializer.save(
            creator=self.request.user,
            season=active_season,
            invite_code=generate_invite_code(),
        )


@extend_schema(tags=["rounds"], summary="Деталі раунду за invite-кодом зі списком подій та коефіцієнтами")
class RoundDetailByCodeView(generics.RetrieveAPIView):
    queryset = Round.objects.select_related('creator', 'season').prefetch_related('events')
    serializer_class = RoundDetailSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'invite_code'


@extend_schema(tags=["rounds"], summary="Змінити статус раунду (open -> locked, лише ведучий)")
class RoundStatusUpdateView(generics.UpdateAPIView):
    queryset = Round.objects.all()
    serializer_class = RoundStatusUpdateSerializer
    permission_classes = [permissions.IsAuthenticated, IsRoundCreator]
    http_method_names = ['patch']


@extend_schema(tags=["events"], summary="Додати подію в раунд (лише ведучий)")
class RoundEventCreateView(generics.CreateAPIView):
    permission_classes = [permissions.IsAuthenticated, IsNotBanned, IsRoundCreator]
    serializer_class = EventSerializer

    def get_round(self):
        round_obj = get_object_or_404(Round, pk=self.kwargs['pk'])
        self.check_object_permissions(self.request, round_obj)
        return round_obj

    def perform_create(self, serializer):
        round_obj = self.get_round()
        if round_obj.status != Round.Status.OPEN:
            raise ValidationError({"detail": "Не можна додавати події у закритий або завершений раунд."})
        event = serializer.save(round=round_obj)
        broadcast_round_event(
            round_obj.invite_code,
            "event_created",
            EventSerializer(event).data,
        )


@extend_schema(
    tags=["bets"],
    summary="Зробити ставку на подію",
    request=BetCreateSerializer,
    responses={201: BetCreateSerializer},
)
class EventBetCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsNotBanned]

    def post(self, request, pk):
        serializer = BetCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        prediction = serializer.validated_data['prediction']
        bet_amount = serializer.validated_data['bet_amount']
        bonus_obj = serializer.validated_data.get('bonus')

        with transaction.atomic():
            event = get_object_or_404(
                Event.objects.select_for_update().select_related('round'),
                pk=pk,
            )

            if event.round.status != Round.Status.OPEN or event.status != Event.Status.PENDING:
                raise ValidationError({"detail": "Прийом ставок на цю подію закрито."})

            if Bet.objects.filter(user=request.user, event=event).exists():
                raise ValidationError({"detail": "Ви вже зробили ставку на цю подію."})

            user = type(request.user).objects.select_for_update().get(pk=request.user.pk)
            if user.balance < bet_amount:
                raise ValidationError({"detail": "Недостатньо жетонів на балансі."})

            locked_bonus = None
            # блокуємо запис інвентаря від повторного списання і перевіряємо власника та доступність бонусу
            if bonus_obj is not None:
                locked_bonus = UserInventory.objects.select_for_update().select_related('item').filter(
                    pk=bonus_obj.pk,
                    user=user,
                ).first()
                if locked_bonus is None:
                    raise ValidationError({"detail": "Бонус не знайдено або він вам не належить."})
                if locked_bonus.is_used:
                    raise ValidationError({"detail": "Цей бонус уже використано."})
                if locked_bonus.item.category != 'bonus':
                    raise ValidationError({"detail": "Цей предмет не є ігровим бонусом."})

                locked_bonus.is_used = True
                locked_bonus.save(update_fields=['is_used'])

            user.balance -= bet_amount
            user.save(update_fields=['balance'])

            if prediction:
                event.pool_happened += bet_amount
                event.save(update_fields=['pool_happened'])
            else:
                event.pool_not_happened += bet_amount
                event.save(update_fields=['pool_not_happened'])

            bet = Bet.objects.create(
                user=user,
                event=event,
                prediction=prediction,
                bet_amount=bet_amount,
                bonus=locked_bonus,
            )

            Transaction.objects.create(
                user=user,
                amount=-bet_amount,
                type=Transaction.Type.BET,
                reference_id=bet.id,
                description=f"Ставка на подію #{event.id}",
            )

            broadcast_round_event(
                event.round.invite_code,
                "bet_placed",
                EventSerializer(event).data,
            )

        return Response(BetCreateSerializer(bet).data, status=status.HTTP_201_CREATED)


@extend_schema(
    tags=["events"],
    summary="Завершити подію та розподілити виграші (лише ведучий)",
    request=EventResolveSerializer,
    responses={200: EventSerializer},
)
class EventResolveView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsNotBanned, IsRoundCreator]

    def post(self, request, pk):
        serializer = EventResolveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        outcome = serializer.validated_data['outcome']

        with transaction.atomic():
            event = get_object_or_404(
                Event.objects.select_for_update().select_related('round'),
                pk=pk,
            )
            self.check_object_permissions(request, event.round)

            if event.status != Event.Status.PENDING:
                raise ValidationError({"detail": "Ця подія вже завершена або скасована."})

            bets = list(
                Bet.objects.select_for_update()
                .select_related('user', 'bonus__item')
                .filter(event=event, status=Bet.Status.ACTIVE)
            )

            if outcome == Event.Status.CANCELLED:
                for bet in bets:
                    bet.status = Bet.Status.REFUNDED
                    bet.payout = bet.bet_amount
                    bet.save(update_fields=['status', 'payout'])

                    bet.user.balance += bet.bet_amount
                    bet.user.save(update_fields=['balance'])

                    Transaction.objects.create(
                        user=bet.user,
                        amount=bet.bet_amount,
                        type=Transaction.Type.REFUND,
                        reference_id=bet.id,
                        description=f"Повернення ставки через скасування події #{event.id}",
                    )
            else:
                happened = (outcome == Event.Status.HAPPENED)
                total_pool = event.pool_happened + event.pool_not_happened
                win_pool = event.pool_happened if happened else event.pool_not_happened

                for bet in bets:
                    effect_code = bet.bonus.item.effect_code if bet.bonus else None

                    if bet.prediction == happened:
                        base_payout = int(bet.bet_amount * total_pool / win_pool) if win_pool > 0 else bet.bet_amount
                        if effect_code == 'double_win':
                            net_profit = max(0, base_payout - bet.bet_amount)
                            payout = bet.bet_amount + net_profit * 2
                        else:
                            payout = base_payout

                        bet.status = Bet.Status.WON
                        bet.payout = payout
                        bet.save(update_fields=['status', 'payout'])

                        if payout > 0:
                            bet.user.balance += payout
                            bet.user.save(update_fields=['balance'])
                            Transaction.objects.create(
                                user=bet.user,
                                amount=payout,
                                type=Transaction.Type.WIN,
                                reference_id=bet.id,
                                description=f"Виграш за ставкою на подію #{event.id}",
                            )
                    else:
                        if effect_code == 'insurance_50':
                            refund_amount = int(bet.bet_amount * 0.5)
                            bet.status = Bet.Status.LOST
                            bet.payout = refund_amount
                            bet.save(update_fields=['status', 'payout'])

                            if refund_amount > 0:
                                bet.user.balance += refund_amount
                                bet.user.save(update_fields=['balance'])
                                Transaction.objects.create(
                                    user=bet.user,
                                    amount=refund_amount,
                                    type=Transaction.Type.REFUND,
                                    reference_id=bet.id,
                                    description=f"Страховка 50% за ставкою на подію #{event.id}",
                                )
                        else:
                            bet.status = Bet.Status.LOST
                            bet.payout = 0
                            bet.save(update_fields=['status', 'payout'])

            event.status = outcome
            event.resolved_at = timezone.now()
            event.save(update_fields=['status', 'resolved_at'])

        broadcast_round_event(
            event.round.invite_code,
            "event_resolved",
            EventSerializer(event).data,
        )

        notify_event_resolved(event)

        return Response(EventSerializer(event).data, status=status.HTTP_200_OK)


@extend_schema(tags=["users"], summary="Історія транзакцій поточного користувача")
class UserTransactionListView(generics.ListAPIView):
    serializer_class = TransactionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Transaction.objects.filter(user=self.request.user).order_by('-created_at')
