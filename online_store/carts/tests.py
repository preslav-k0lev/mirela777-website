from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from products.models import Category, Product, ProductVariant
from .models import Cart, CartProductVariant

User = get_user_model()


class CartTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Спални комплекти')
        self.product = Product.objects.create(
            name='Памучен сатен Комплект',
            title='Памучен сатен Комплект',
            slug='pamuchen-saten-komplekt',
            description='Описание',
            category=self.category,
            is_active=True,
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            size='200x220',
            sku='SAT-200',
            price=Decimal('60.00'),
            cogs_price=Decimal('30.00'),
            quantity=10,
            is_in_stock=True,
        )
        self.out_of_stock_variant = ProductVariant.objects.create(
            product=self.product,
            size='150x210',
            sku='SAT-150',
            price=Decimal('45.00'),
            cogs_price=Decimal('20.00'),
            quantity=0,
            is_in_stock=False,
        )
        self.user = User.objects.create_user(
            username='buyer',
            email='buyer@example.com',
            password='StrongPassword123!',
        )

    def test_empty_cart_renders_cleanly(self):
        response = self.client.get(reverse('cart'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Количката ви е празна')
        self.assertContains(response, 'id="cart-count">0</span>')

    def test_anonymous_add_update_and_remove_cart_flow(self):
        add_resp = self.client.post(
            reverse('add_to_cart'),
            {'variant_id': self.variant.pk, 'quantity': 2},
        )
        self.assertEqual(add_resp.status_code, 302)

        cart_resp = self.client.get(reverse('cart'))
        self.assertEqual(cart_resp.status_code, 200)
        self.assertContains(cart_resp, self.product.name)
        self.assertContains(cart_resp, '120.00 €')
        self.assertContains(cart_resp, '2 артикула')
        self.assertContains(cart_resp, 'id="cart-count">2</span>')
        self.assertContains(cart_resp, 'безплатна доставка')

        update_resp = self.client.post(
            reverse('cart_update', args=[self.variant.pk]),
            {'quantity': 1},
        )
        self.assertRedirects(update_resp, reverse('cart'))

        cart_after = self.client.get(reverse('cart'))
        self.assertContains(cart_after, '60.00 €')
        self.assertContains(cart_after, '1 артикул')
        self.assertContains(cart_after, '40.00 €')  # remaining for free shipping

        remove_resp = self.client.post(reverse('cart_remove', args=[self.variant.pk]))
        self.assertRedirects(remove_resp, reverse('cart'))
        self.assertContains(self.client.get(reverse('cart')), 'Количката ви е празна')

    def test_add_to_cart_ajax_handles_valid_and_invalid_inputs(self):
        ok_resp = self.client.post(
            reverse('add_to_cart'),
            {'variant_id': self.variant.pk, 'quantity': 2},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertEqual(ok_resp.json()['success'], True)
        self.assertEqual(ok_resp.json()['total_cart_items'], 2)

        bad_resp = self.client.post(
            reverse('add_to_cart'),
            {'variant_id': '', 'quantity': 'abc'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(bad_resp.status_code, 400)
        self.assertEqual(bad_resp.json()['success'], False)

    def test_invalid_inputs_and_get_requests_do_not_crash(self):
        # Empty variant_id or non-numeric quantity should not throw 500 ValueError.
        r1 = self.client.post(reverse('add_to_cart'), {'variant_id': '', 'quantity': ''})
        self.assertEqual(r1.status_code, 302)

        r2 = self.client.post(reverse('add_to_cart'), {'variant_id': 'invalid', 'quantity': '3'})
        self.assertEqual(r2.status_code, 302)

        r3 = self.client.post(
            reverse('add_to_cart'),
            {'variant_id': self.out_of_stock_variant.pk, 'quantity': 1},
        )
        self.assertEqual(r3.status_code, 302)
        self.assertEqual(self.client.get(reverse('cart')).context['total_quantity'], 0)

        # GET requests on POST endpoints redirect cleanly instead of returning 405.
        self.assertEqual(self.client.get(reverse('add_to_cart')).status_code, 302)
        self.assertEqual(
            self.client.get(reverse('cart_update', args=[self.variant.pk])).status_code,
            302,
        )
        self.assertEqual(
            self.client.get(reverse('cart_remove', args=[self.variant.pk])).status_code,
            302,
        )

    def test_corrupted_session_cart_recovers_cleanly(self):
        session = self.client.session
        session['cart'] = {
            '': 1,
            'bad-key': 2,
            str(self.variant.pk): '2',
            '999999': 1,
        }
        session.save()

        resp = self.client.get(reverse('cart'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['total_quantity'], 2)
        self.assertContains(resp, self.product.name)

        session['cart'] = 'corrupted-string'
        session.save()
        resp2 = self.client.get(reverse('cart'))
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(resp2.context['total_quantity'], 0)

    def test_authenticated_cart_with_duplicate_cart_rows_and_session_merge(self):
        # Anonymous user adds 1 item before logging in.
        self.client.post(reverse('add_to_cart'), {'variant_id': self.variant.pk, 'quantity': 1})

        # Simulate duplicate Cart rows existing in DB for the user.
        first_cart = Cart.objects.create(user=self.user)
        Cart.objects.create(user=self.user)
        CartProductVariant.objects.create(
            cart=first_cart,
            product_variant=self.variant,
            quantity=2,
        )

        login_resp = self.client.post(
            reverse('login'),
            {'username': self.user.email, 'password': 'StrongPassword123!'},
        )
        self.assertEqual(login_resp.status_code, 302)

        cart_resp = self.client.get(reverse('cart'))
        self.assertEqual(cart_resp.status_code, 200)
        self.assertEqual(cart_resp.context['total_quantity'], 3)
        self.assertContains(cart_resp, 'id="cart-count">3</span>')

        # Adding another item does not fail with MultipleObjectsReturned.
        add_resp = self.client.post(
            reverse('add_to_cart'),
            {'variant_id': self.variant.pk, 'quantity': 1},
        )
        self.assertEqual(add_resp.status_code, 302)
        self.assertEqual(self.client.get(reverse('cart')).context['total_quantity'], 4)

    def test_remove_deleted_variant_from_session_cart(self):
        session = self.client.session
        session['cart'] = {'888888': 2}
        session.save()

        resp = self.client.post(reverse('cart_remove', args=[888888]))
        self.assertRedirects(resp, reverse('cart'))
