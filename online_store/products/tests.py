from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .custom_sizing import CustomSizeValidationError, parse_and_calculate_custom_size
from .models import Category, Product, ProductVariant


class CustomSizeProductTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(
            name='Спално бельо',
            allow_custom_size=True,
            default_custom_price_per_sqm=Decimal('6.00'),
        )
        self.product = Product.objects.create(
            name='Комплект от памучен сатен',
            title='Комплект от памучен сатен',
            slug='komplekt-pamuchen-saten',
            description='Описание',
            category=self.category,
            pillow_cases=2,
            allow_custom_size=True,
            is_active=True,
        )
        self.standard_variant = ProductVariant.objects.create(
            product=self.product,
            size='200x220',
            sku='SAT-STD-200',
            price=Decimal('89.99'),
            cogs_price=Decimal('45.00'),
            quantity=5,
            is_in_stock=True,
        )
        self.custom_variant = self.product.sync_custom_variant()

    def test_get_min_price_ignores_zero_price_custom_variant(self):
        self.assertEqual(self.product.get_min_price(), Decimal('89.99'))

    def test_custom_variant_validation_requires_price_or_rate(self):
        bad_variant = ProductVariant(
            product=self.product,
            size='Ушиване по размер 2',
            sku='SAT-BAD-CUSTOM',
            price=Decimal('0.00'),
            cogs_price=Decimal('0.00'),
            price_per_sqm=None,
            is_custom_size=True,
        )
        with self.assertRaises(ValidationError):
            bad_variant.full_clean()

    def test_parse_and_calculate_custom_size_full_set(self):
        dims, price = parse_and_calculate_custom_size(
            {
                'sheet_width': '200',
                'sheet_length': '240',
                'duvet_width': '200',
                'duvet_length': '220',
                'pillowcase_count': '2',
                'pillowcase_width': '50',
                'pillowcase_length': '70',
                'custom_note': 'С ластик',
            },
            self.custom_variant,
        )
        # 4.80 + 8.80 + 1.40 = 15.00 m² * 6.00 €/m² = 90.00 €
        self.assertEqual(dims['area_sqm'], '15.00')
        self.assertEqual(dims['note'], 'С ластик')
        self.assertEqual(price, Decimal('90.00'))

    def test_parse_and_calculate_custom_size_with_base_fee_and_partial_set(self):
        self.custom_variant.price = Decimal('10.00')
        self.custom_variant.save(update_fields=['price'])

        dims, price = parse_and_calculate_custom_size(
            {
                'sheet_width': '200',
                'sheet_length': '240',
                'pillowcase_count': '0',
            },
            self.custom_variant,
        )
        # 4.80 m² * 6.00 + 10.00 = 38.80 €
        self.assertEqual(dims['area_sqm'], '4.80')
        self.assertEqual(price, Decimal('38.80'))

    def test_parse_and_calculate_custom_size_validation_errors(self):
        with self.assertRaises(CustomSizeValidationError):
            parse_and_calculate_custom_size({}, self.custom_variant)

        with self.assertRaises(CustomSizeValidationError):
            parse_and_calculate_custom_size(
                {'sheet_width': '200', 'sheet_length': ''},
                self.custom_variant,
            )

        with self.assertRaises(CustomSizeValidationError):
            parse_and_calculate_custom_size(
                {'pillowcase_count': '2', 'pillowcase_width': '50', 'pillowcase_length': ''},
                self.custom_variant,
            )

        with self.assertRaises(CustomSizeValidationError):
            parse_and_calculate_custom_size(
                {'sheet_width': '10', 'sheet_length': '200'},
                self.custom_variant,
            )

    def test_product_detail_renders_custom_variant_radio_and_inputs(self):
        resp = self.client.get(reverse('product_detail', args=[self.product.slug]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'type="radio"')
        self.assertContains(resp, 'Ушиване по размер')
        self.assertContains(resp, 'id="customSizePanel"')
        self.assertContains(resp, 'name="sheet_width"')
        self.assertContains(resp, 'name="duvet_width"')
        self.assertContains(resp, 'name="pillowcase_width"')

        # Disabling custom variant hides it from product detail
        self.custom_variant.is_in_stock = False
        self.custom_variant.save(update_fields=['is_in_stock'])
        resp_hidden = self.client.get(reverse('product_detail', args=[self.product.slug]))
        self.assertNotContains(resp_hidden, 'data-is-custom="true"')
