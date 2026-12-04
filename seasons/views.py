from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from game.models import Bet
from users.models import UserBan
from users.permissions import IsModerator

from seasons.models import AuditLog, Season
from seasons.serializers import (
    AuditLogSerializer, BanCreateSerializer, BanSerializer, LeaderboardUserSerializer,
    SeasonCreateSerializer, SeasonSerializer, ShopItemCreateSerializer,
)

from datetime import timedelta


User = get_user_model()


@extend_schema_view(
    get=extend_schema(
        tags=["Seasons"],
        summary="Таблиця лідерів (Топ-20)",
        description="Повертає топ-20 активних гравців за балансом або за чистим виграшем у межах вказаного сезону.",
        parameters=[
            OpenApiParameter(
                name="season_id",
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                required=False,
                description="ID сезону для фільтрації рейтингу за чистим виграшем.",
            ),
        ],
        responses={200: LeaderboardUserSerializer(many=True)},
    )
)
class LeaderboardView(APIView):
    # GET /api/seasons/leaderboard/ - топ-20 гравців без активного бану.
    # без параметрів сортує за балансом, з ?season_id=N - за чистим виграшем у сезоні.

    permission_classes = [AllowAny]

    def get(self, request):
        banned_ids = (
            UserBan.objects.filter(is_active=True)
            .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))
            .values_list("user_id", flat=True)
        )
        season_id = request.query_params.get("season_id")
        result = []

        if season_id is None:
            users = (
                User.objects.exclude(id__in=banned_ids)
                .select_related("title", "frame", "name_color")
                .order_by("-balance", "username")[:20]
            )
            for place, user in enumerate(users, start=1):
                entry = dict(LeaderboardUserSerializer(user).data)
                entry["rank"] = place
                result.append(entry)
            return Response(result)

        if not season_id.isdigit():
            return Response({"detail": "season_id має бути числом."}, status=400)

        # чистий виграш = виплата мінус ставка, по завершених ставках сезону
        rows = list(
            Bet.objects.filter(event__round__season_id=season_id, status__in=["won", "lost"])
            .exclude(user_id__in=banned_ids)
            .values("user_id")
            .annotate(score=Sum(F("payout") - F("bet_amount")))
            .order_by("-score", "user_id")[:20]
        )
        users = User.objects.select_related("title", "frame", "name_color").in_bulk(
            [row["user_id"] for row in rows]
        )
        for place, row in enumerate(rows, start=1):
            entry = dict(LeaderboardUserSerializer(users[row["user_id"]]).data)
            entry["rank"] = place
            entry["score"] = row["score"]
            result.append(entry)
        return Response(result)


@extend_schema_view(
    post=extend_schema(
        tags=["Moderation"],
        summary="Забанити користувача",
        request=BanCreateSerializer,
        responses={201: BanSerializer},
    )
)
class BanCreateView(APIView):
    # POST /api/moderation/bans/ - забанити користувача

    permission_classes = [IsModerator]

    def post(self, request):
        serializer = BanCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        target = User.objects.get(id=data["user_id"])
        ban = UserBan.objects.create(
            user=target,
            banned_by=request.user,
            reason=data["reason"],
            expires_at=data.get("expires_at"),
        )
        AuditLog.objects.create(
            actor=request.user,
            action="ban_user",
            target_model="UserBan",
            target_id=ban.id,
            details=f"Бан користувача {target.username}: {ban.reason}",
        )
        return Response(BanSerializer(ban).data, status=status.HTTP_201_CREATED)


@extend_schema_view(
    patch=extend_schema(
        tags=["Moderation"],
        summary="Зняти бан із користувача",
        request=None,
        responses={200: BanSerializer},
    )
)
class BanRevokeView(APIView):
    # PATCH /api/moderation/bans/{id}/revoke/ - зняти бан

    permission_classes = [IsModerator]

    def patch(self, request, pk):
        ban = get_object_or_404(UserBan, pk=pk)
        if not ban.is_active:
            return Response({"detail": "Бан уже знято."}, status=400)

        ban.is_active = False
        ban.save()
        AuditLog.objects.create(
            actor=request.user,
            action="revoke_ban",
            target_model="UserBan",
            target_id=ban.id,
            details=f"Знято бан користувача {ban.user.username}",
        )
        return Response(BanSerializer(ban).data)


@extend_schema_view(
    post=extend_schema(
        tags=["Moderation"],
        summary="Створити новий товар у магазині",
    )
)
class ShopItemCreateView(generics.CreateAPIView):
    # POST /api/moderation/shop-items/ - створити товар

    serializer_class = ShopItemCreateSerializer
    permission_classes = [IsModerator]

    def perform_create(self, serializer):
        item = serializer.save()
        AuditLog.objects.create(
            actor=self.request.user,
            action="create_shop_item",
            target_model="ShopItem",
            target_id=item.id,
            details=f"Створено товар '{item.name}' за {item.price} жетонів",
        )


@extend_schema_view(
    post=extend_schema(
        tags=["Moderation"],
        summary="Закрити поточний сезон і розпочати новий",
        request=SeasonCreateSerializer,
        responses={201: SeasonSerializer},
    )
)
class SeasonCreateView(APIView):
    # POST /api/moderation/seasons/ - закрити поточний сезон і відкрити новий

    permission_classes = [IsModerator]

    def post(self, request):
        serializer = SeasonCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        today = timezone.localdate()

        with transaction.atomic():
            Season.objects.filter(is_active=True).update(is_active=False, end_date=today)
            season = Season.objects.create(
                title=serializer.validated_data["title"],
                start_date=today,
                end_date=today + timedelta(days=90),
                is_active=True,
            )
            AuditLog.objects.create(
                actor=request.user,
                action="create_season",
                target_model="Season",
                target_id=season.id,
                details=f"Створено новий сезон '{season.title}'",
            )
        return Response(SeasonSerializer(season).data, status=status.HTTP_201_CREATED)


@extend_schema_view(
    get=extend_schema(
        tags=["Moderation"],
        summary="Журнал дій модераторів (останні 50 записів)",
    )
)
class AuditLogView(generics.ListAPIView):
    # GET /api/moderation/audit-log/ - останні 50 дій модераторів

    serializer_class = AuditLogSerializer
    permission_classes = [IsModerator]

    def get_queryset(self):
        return AuditLog.objects.select_related("actor").order_by("-created_at")[:50]
