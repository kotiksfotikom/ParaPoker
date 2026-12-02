from django.shortcuts import render

from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated

from .serializers import MeSerializer, PublicProfileSerializer, RegisterSerializer

User = get_user_model()


@extend_schema(tags=["auth"], summary="Реєстрація (+1000 жетонів стартового бонусу)")
class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    authentication_classes = []


@extend_schema(tags=["users"], summary="Поточний користувач")
class MeView(generics.RetrieveAPIView): # без перевірки на бан щоб забанений користувач бачив що він в бані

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
