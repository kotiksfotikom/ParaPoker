import random
import string
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError

from seasons.models import Season
from .models import Round
from users.permissions import IsNotBanned, IsRoundCreator
from .serializers import (
    RoundListCreateSerializer,
    RoundDetailSerializer,
    RoundStatusUpdateSerializer,
    EventSerializer,
)


def generate_invite_code(length=6):
    chars = string.ascii_uppercase + string.digits
    while True:
        code = ''.join(random.choices(chars, k=length))
        if not Round.objects.filter(invite_code=code).exists():
            return code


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


class RoundDetailByCodeView(generics.RetrieveAPIView):
    queryset = Round.objects.select_related('creator', 'season').prefetch_related('events')
    serializer_class = RoundDetailSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'invite_code'


class RoundStatusUpdateView(generics.UpdateAPIView):
    queryset = Round.objects.all()
    serializer_class = RoundStatusUpdateSerializer
    permission_classes = [permissions.IsAuthenticated, IsRoundCreator]
    http_method_names = ['patch']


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
        serializer.save(round=round_obj)
