from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users.permissions import IsNotBanned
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
