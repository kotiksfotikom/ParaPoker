from django.urls import path
from game.views import (
    RoundListCreateView,
    RoundDetailByCodeView,
    RoundStatusUpdateView,
    RoundEventCreateView,
    EventBetCreateView,
    EventResolveView,
)

urlpatterns = [
    path('rounds/', RoundListCreateView.as_view(), name='round-list-create'),
    path('rounds/<int:pk>/status/', RoundStatusUpdateView.as_view(), name='round-status-update'),
    path('rounds/<int:pk>/events/', RoundEventCreateView.as_view(), name='round-event-create'),
    path('rounds/<str:invite_code>/', RoundDetailByCodeView.as_view(), name='round-detail-by-code'),
    path('events/<int:pk>/bets/', EventBetCreateView.as_view(), name='event-bet-create'),
    path('events/<int:pk>/resolve/', EventResolveView.as_view(), name='event-resolve'),
]
