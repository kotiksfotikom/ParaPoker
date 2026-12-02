from datetime import date, timedelta
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from seasons.models import Season
from game.models import Round, Event

User = get_user_model()


class RoundAndEventTests(APITestCase):
    def setUp(self):
        self.creator = User.objects.create_user(
            username='creator_user',
            email='creator@example.com',
            password='password123',
        )
        self.other_user = User.objects.create_user(
            username='other_user',
            email='other@example.com',
            password='password123',
        )
        self.season = Season.objects.create(
            title='Осінній семестр 2026',
            start_date=date.today(),
            end_date=date.today() + timedelta(days=90),
            is_active=True,
        )

    def test_create_round_and_event_success(self):
        self.client.force_authenticate(user=self.creator)

        # Створення раунду
        round_url = reverse('round-list-create')
        round_res = self.client.post(round_url, {'title': 'Пара з матаналізу'}, format='json')

        self.assertEqual(round_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(round_res.data['creator'], self.creator.id)
        self.assertEqual(round_res.data['season'], self.season.id)
        self.assertEqual(len(round_res.data['invite_code']), 6)

        round_id = round_res.data['id']
        invite_code = round_res.data['invite_code']

        # Додавання події в раунд
        event_url = reverse('round-event-create', kwargs={'pk': round_id})
        event_res = self.client.post(
            event_url,
            {'description': 'Викладач скаже "очевидно" більше 5 разів'},
            format='json',
        )

        self.assertEqual(event_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Event.objects.filter(round_id=round_id).count(), 1)

        # Перевірка деталей раунду за invite_code
        detail_url = reverse('round-detail-by-code', kwargs={'invite_code': invite_code})
        detail_res = self.client.get(detail_url)

        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(detail_res.data['events']), 1)
        self.assertEqual(detail_res.data['events'][0]['odds_happened'], 1.0)

    def test_other_user_cannot_add_event_to_foreign_round(self):
        round_obj = Round.objects.create(
            season=self.season,
            creator=self.creator,
            title='Закрита тусовка',
            invite_code='ABC123',
        )

        self.client.force_authenticate(user=self.other_user)
        event_url = reverse('round-event-create', kwargs={'pk': round_obj.id})
        res = self.client.post(
            event_url,
            {'description': 'Ліва подія'},
            format='json',
        )

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Event.objects.count(), 0)

    def test_cannot_add_event_to_locked_round(self):
        round_obj = Round.objects.create(
            season=self.season,
            creator=self.creator,
            title='Раунд без нових ставок',
            invite_code='LCK999',
            status=Round.Status.LOCKED,
        )

        self.client.force_authenticate(user=self.creator)
        event_url = reverse('round-event-create', kwargs={'pk': round_obj.id})
        res = self.client.post(
            event_url,
            {'description': 'Пізня подія'},
            format='json',
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Event.objects.count(), 0)
