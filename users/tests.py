from decimal import Decimal

from django.contrib.auth.models import User
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import resolve, reverse

from .models import UserProfile
from .views import balance


class BalanceViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='test-user',
            password='test-password',
        )
        self.profile = UserProfile.objects.create(user=self.user)
        self.url = reverse('balance')

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            reverse('login'),
        )

    def test_authenticated_user_can_view_balance(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'users/balance.html')
        self.assertContains(response, '0.00$')

    def test_valid_amount_increases_balance(self):
        self.client.force_login(self.user)

        response = self.client.post(self.url, {'amount': '25.50'})

        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.userBalance, Decimal('25.50'))
        self.assertEqual(
            [str(message) for message in get_messages(response.wsgi_request)],
            ['Funds added successfully.'],
        )

    def test_invalid_amount_does_not_change_balance(self):
        self.client.force_login(self.user)

        response = self.client.post(self.url, {'amount': '-5'})

        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.userBalance, Decimal('0.00'))
        self.assertEqual(
            [str(message) for message in get_messages(response.wsgi_request)],
            ['Enter a positive amount.'],
        )

    def test_user_without_profile_gets_profile_created_on_balance_access(self):
        user_without_profile = User.objects.create_user(
            username='no-profile-user',
            password='test-password',
        )
        self.client.force_login(user_without_profile)

        response = self.client.post(self.url, {'amount': '10.00'})

        self.assertEqual(response.status_code, 200)
        user_without_profile.refresh_from_db()
        self.assertEqual(user_without_profile.userprofile.userBalance, Decimal('10.00'))

    def test_non_finite_amount_does_not_change_balance(self):
        self.client.force_login(self.user)

        for value in ('Infinity', 'NaN'):
            response = self.client.post(self.url, {'amount': value})
            self.assertEqual(response.status_code, 200)

        self.profile.refresh_from_db()
        self.assertEqual(self.profile.userBalance, Decimal('0.00'))


class UsersUrlTests(TestCase):
    def test_balance_url_resolves_to_balance_view(self):
        match = resolve('/users/balance/')

        self.assertEqual(match.func, balance)

    def test_balance_named_url_generates_expected_path(self):
        self.assertEqual(reverse('balance'), '/users/balance/')
