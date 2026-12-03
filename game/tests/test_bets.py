from datetime import date, timedelta
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from seasons.models import Season
from shop.models import ShopItem, UserInventory
from game.models import Round, Event, Bet, Transaction

User = get_user_model()


class BettingAndResolveTests(APITestCase):
    def setUp(self):
        self.creator = User.objects.create_user(
            username='host',
            email='host@example.com',
            password='Password123!',
            balance=1000,
        )
        self.winner = User.objects.create_user(
            username='winner',
            email='winner@example.com',
            password='Password123!',
            balance=1000,
        )
        self.loser = User.objects.create_user(
            username='loser',
            email='loser@example.com',
            password='Password123!',
            balance=1000,
        )
        self.season = Season.objects.create(
            title='Осінній сезон 2026',
            start_date=date.today(),
            end_date=date.today() + timedelta(days=90),
            is_active=True,
        )
        self.round = Round.objects.create(
            season=self.season,
            creator=self.creator,
            title='Лекція з баз даних',
            invite_code='DB2026',
            status=Round.Status.OPEN,
        )
        self.event = Event.objects.create(
            round=self.round,
            description='Упаде проєктор під час презентації',
        )

    def test_bet_and_resolve_payout_calculation(self):
        # переможець ставить 100 на True, переможений ставить 300 на False
        # загальний банк = 400, win_pool = 100 -> payout = int(100 * 400 / 100) = 400
        bet_url = reverse('event-bet-create', kwargs={'pk': self.event.id})

        self.client.force_authenticate(user=self.winner)
        res1 = self.client.post(bet_url, {'prediction': True, 'bet_amount': 100}, format='json')
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)

        self.client.force_authenticate(user=self.loser)
        res2 = self.client.post(bet_url, {'prediction': False, 'bet_amount': 300}, format='json')
        self.assertEqual(res2.status_code, status.HTTP_201_CREATED)

        self.event.refresh_from_db()
        self.assertEqual(self.event.pool_happened, 100)
        self.assertEqual(self.event.pool_not_happened, 300)

        # ведучий завершує подію з результатом happened
        self.client.force_authenticate(user=self.creator)
        resolve_url = reverse('event-resolve', kwargs={'pk': self.event.id})
        resolve_res = self.client.post(resolve_url, {'outcome': 'happened'}, format='json')
        self.assertEqual(resolve_res.status_code, status.HTTP_200_OK)

        self.winner.refresh_from_db()
        self.loser.refresh_from_db()
        self.assertEqual(self.winner.balance, 1300)  # 1000 - 100 + 400
        self.assertEqual(self.loser.balance, 700)    # 1000 - 300

        # перевірка GET /api/users/me/transactions/
        self.client.force_authenticate(user=self.winner)
        tx_res = self.client.get(reverse('users-me-transactions'))
        self.assertEqual(tx_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(tx_res.data), 2)

    def test_insurance_and_double_win_bonuses(self):
        double_item = ShopItem.objects.create(
            name='Подвійний виграш',
            category=ShopItem.Category.BONUS,
            effect_code='double_win',
            price=200,
        )
        insurance_item = ShopItem.objects.create(
            name='Страховка 50%',
            category=ShopItem.Category.BONUS,
            effect_code='insurance_50',
            price=150,
        )
        inv_double = UserInventory.objects.create(user=self.winner, item=double_item)
        inv_insurance = UserInventory.objects.create(user=self.loser, item=insurance_item)

        bet_url = reverse('event-bet-create', kwargs={'pk': self.event.id})

        # winner ставить 100 із double_win
        self.client.force_authenticate(user=self.winner)
        self.client.post(
            bet_url,
            {'prediction': True, 'bet_amount': 100, 'bonus': inv_double.id},
            format='json',
        )

        # loser ставить 200 із insurance_50
        self.client.force_authenticate(user=self.loser)
        self.client.post(
            bet_url,
            {'prediction': False, 'bet_amount': 200, 'bonus': inv_insurance.id},
            format='json',
        )

        inv_double.refresh_from_db()
        inv_insurance.refresh_from_db()
        self.assertTrue(inv_double.is_used)
        self.assertTrue(inv_insurance.is_used)

        # ведучий завершує подію (happened)
        # total_pool = 300, win_pool = 100 -> base_payout = 300, чистий виграш = 200
        # з double_win: 100 + 200 * 2 = 500 -> баланс winner: 900 + 500 = 1400
        # з insurance_50: повернення 50% від 200 = 100 -> баланс loser: 800 + 100 = 900
        self.client.force_authenticate(user=self.creator)
        self.client.post(
            reverse('event-resolve', kwargs={'pk': self.event.id}),
            {'outcome': 'happened'},
            format='json',
        )

        self.winner.refresh_from_db()
        self.loser.refresh_from_db()
        self.assertEqual(self.winner.balance, 1400)
        self.assertEqual(self.loser.balance, 900)

    def test_bet_exceeding_balance_or_locked_round_returns_400(self):
        bet_url = reverse('event-bet-create', kwargs={'pk': self.event.id})
        self.client.force_authenticate(user=self.winner)

        # більше балансу (баланс 1000)
        res_over = self.client.post(bet_url, {'prediction': True, 'bet_amount': 1500}, format='json')
        self.assertEqual(res_over.status_code, status.HTTP_400_BAD_REQUEST)

        # закритий раунд
        self.round.status = Round.Status.LOCKED
        self.round.save(update_fields=['status'])
        res_locked = self.client.post(bet_url, {'prediction': True, 'bet_amount': 100}, format='json')
        self.assertEqual(res_locked.status_code, status.HTTP_400_BAD_REQUEST)

    def test_non_creator_cannot_resolve_event(self):
        self.client.force_authenticate(user=self.winner)
        resolve_url = reverse('event-resolve', kwargs={'pk': self.event.id})
        res = self.client.post(resolve_url, {'outcome': 'happened'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
