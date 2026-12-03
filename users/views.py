import random

from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.core.cache import cache

from users.permissions import IsBotSecret, IsNotBanned
from users.serializers import MeSerializer, PublicProfileSerializer, RegisterSerializer, EquipSerializer

User = get_user_model()


@extend_schema(tags=["auth"], summary="Реєстрація (+1000 жетонів стартового бонусу)")
class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    authentication_classes = []


@extend_schema(tags=["users"], summary="Поточний користувач")
class MeView(generics.RetrieveAPIView):   # без перевірки на бан щоб забанений користувач бачив що він в бані

    serializer_class = MeSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


@extend_schema(tags=["users"], summary="Публічний профіль гравця")
class PublicProfileView(generics.RetrieveAPIView):
    queryset = User.objects.select_related("title", "frame", "name_color")
    serializer_class = PublicProfileSerializer
    permission_classes = [AllowAny]
    lookup_field = "username"
    lookup_url_kwarg = "username"


@extend_schema(
    tags=["users"],
    summary="Екіпірувати або зняти косметичні предмети профілю",
    request=EquipSerializer,
    responses={200: MeSerializer},
)
class EquipView(APIView):
    # PATCH /api/users/me/equip/ - equip або зняти косметику

    permission_classes = [IsAuthenticated, IsNotBanned]

    def patch(self, request):
        serializer = EquipSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        items = serializer.validated_data["items"]
        user = request.user

        if "title" in items:
            user.title = items["title"]
        if "frame" in items:
            user.frame = items["frame"]
        if "name_color" in items:
            user.name_color = items["name_color"]

        user.save()
        return Response(MeSerializer(user).data)


class DiscordLinkCodeView(APIView):
    # POST /api/users/me/discord-link/ - видає 6-значний код на 5 хвилин

    permission_classes = [IsAuthenticated]

    def post(self, request):
        code = str(random.randint(100000, 999999))
        cache.set(f"discord_link:{code}", request.user.id, timeout=300)
        return Response({"code": code, "expires_in": 300})


class DiscordConnectView(APIView):
    # POST /api/users/discord/connect/ - бот прив'язує discord_id за кодом

    authentication_classes = []
    permission_classes = [IsBotSecret]

    def post(self, request):
        code = str(request.data.get("code", ""))
        discord_id = str(request.data.get("discord_id", ""))

        if not code or not discord_id:
            return Response({"detail": "Потрібні code і discord_id."}, status=400)

        user_id = cache.get(f"discord_link:{code}")
        if user_id is None:
            return Response({"detail": "Невірний або прострочений код."}, status=400)

        if User.objects.filter(discord_id=discord_id).exists():
            return Response({"detail": "Цей Discord-акаунт уже прив'язано."}, status=400)

        user = User.objects.get(id=user_id)
        user.discord_id = discord_id
        user.save()
        cache.delete(f"discord_link:{code}")

        return Response({"detail": "Discord успішно прив'язано.", "username": user.username})
