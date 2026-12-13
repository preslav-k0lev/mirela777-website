from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AuthPagesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='elena',
            email='elena@example.com',
            password='StrongPassword123!',
            first_name='Елена',
            last_name='Петрова',
        )

    def test_auth_pages_use_storefront_layout_and_styles(self):
        for url_name in ('login', 'register', 'password_reset', 'password_reset_done', 'password_reset_complete'):
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 200, url_name)
            html = response.content.decode('utf-8')
            self.assertIn('auth/css/style.css', html)
            self.assertIn('Mirela 777', html)
            self.assertIn('navbar', html)
            self.assertIn('<footer>', html)
            self.assertNotIn('MIRELA777', html)

    def test_login_page_attributes_and_behavior(self):
        resp = self.client.get(reverse('login'))
        html = resp.content.decode('utf-8')
        self.assertIn('type="email"', html)
        self.assertIn('autocomplete="username"', html)
        self.assertIn('autocomplete="current-password"', html)
        self.assertIn('data-password-toggle="id_password"', html)
        self.assertIn('for="id_username"', html)

        bad = self.client.post(
            reverse('login'),
            {'username': self.user.email, 'password': 'wrong-password'},
        )
        self.assertEqual(bad.status_code, 200)
        self.assertContains(bad, 'Невалиден имейл адрес или парола')

        good = self.client.post(
            f"{reverse('login')}?next=/cart/",
            {'username': self.user.email, 'password': 'StrongPassword123!'},
        )
        self.assertRedirects(good, reverse('cart'))

        # External redirect target must be ignored.
        self.client.logout()
        unsafe_next = self.client.post(
            f"{reverse('login')}?next=https://evil.example.com/",
            {'username': self.user.email, 'password': 'StrongPassword123!'},
        )
        self.assertRedirects(unsafe_next, reverse('products'))

    def test_register_preserves_input_on_error_and_creates_user(self):
        duplicate = self.client.post(
            reverse('register'),
            {
                'first_name': 'Мария',
                'last_name': 'Иванова',
                'username': 'maria_new',
                'email': 'ELENA@EXAMPLE.COM',
                'password1': 'AnotherStrongPass123!',
                'password2': 'AnotherStrongPass123!',
            },
        )
        self.assertEqual(duplicate.status_code, 200)
        self.assertContains(duplicate, 'Този имейл адрес вече е регистриран.')
        self.assertContains(duplicate, 'value="maria_new"')

        ok = self.client.post(
            reverse('register'),
            {
                'first_name': 'Мария',
                'last_name': 'Иванова',
                'username': 'maria_new',
                'email': 'Maria@Example.com',
                'password1': 'AnotherStrongPass123!',
                'password2': 'AnotherStrongPass123!',
            },
        )
        self.assertRedirects(ok, reverse('login'))
        self.assertTrue(User.objects.filter(email='maria@example.com').exists())

    def test_password_reset_flow_and_logout_redirect(self):
        reset_resp = self.client.post(
            reverse('password_reset'),
            {'email': self.user.email},
        )
        self.assertRedirects(reset_resp, reverse('password_reset_done'))

        self.client.force_login(self.user)
        logout_resp = self.client.post(reverse('logout'))
        self.assertRedirects(logout_resp, reverse('products'))
