from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=255, unique=True)
    image = models.ImageField(upload_to='categories/', blank=True, null=True, help_text="Category image")
    is_featured = models.BooleanField(default=False, help_text="Display as large featured card on homepage")
    allow_custom_size = models.BooleanField(
        default=False,
        verbose_name="Поддържа ушиване по размер",
        help_text="Новите продукти в тази категория автоматично получават опция за ушиване по размер.",
    )
    default_custom_price_per_sqm = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        default=Decimal('6.00'),
        verbose_name="Цена на кв.м по подразбиране (€)",
        help_text="Начална цена за кв.м плат при автоматично създаване на вариант 'Ушиване по размер'.",
    )

    class Meta:
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name


class Discount(models.Model):
    promocode = models.CharField(max_length=50, unique=True)
    is_percent = models.BooleanField(default=False, help_text="True = as %, False = as money")
    value = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)
    is_for_whole_order = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.promocode} ({self.value}{'%' if self.is_percent else ' €'})"


class Product(models.Model):
    name = models.CharField(max_length=255)
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    description = models.TextField()
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    material = models.CharField(max_length=255, blank=True, null=True)
    pillow_cases = models.IntegerField(default=0, help_text="Number of pillow cases included")

    # META DATA
    meta_title = models.CharField(max_length=255, blank=True, null=True)
    meta_description = models.TextField(blank=True, null=True)
    tags = models.CharField(max_length=255, blank=True, null=True, help_text="Comma-separated tags")

    # CONTROL
    allow_custom_size = models.BooleanField(
        default=False,
        verbose_name="Ушиване по размер",
        help_text="Активира вариант 'Ушиване по размер', в който клиентът въвежда собствени размери.",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # RELATIONS
    discounts = models.ManyToManyField(Discount, blank=True, related_name='products')

    def get_main_image(self):
        """Returns the URL of the main image across all variants, or None."""
        for variant in self.variants.all():
            if variant.image:
                return variant.image.url
        return None

    def get_min_price(self):
        """Returns the lowest standard variant price, falling back to custom variants."""
        variants = list(self.variants.all())
        standard_prices = [v.price for v in variants if not v.is_custom_size]
        if standard_prices:
            return min(standard_prices)
        custom_prices = [v.price for v in variants if v.price and v.price > 0]
        if custom_prices:
            return min(custom_prices)
        sqm_prices = [v.price_per_sqm for v in variants if v.price_per_sqm]
        return min(sqm_prices) if sqm_prices else None

    def sync_custom_variant(self):
        """Ensure a custom-size variant exists and matches allow_custom_size."""
        existing = self.variants.filter(is_custom_size=True).first()
        if self.allow_custom_size:
            if existing:
                if not existing.is_in_stock:
                    existing.is_in_stock = True
                    existing.save(update_fields=['is_in_stock'])
                return existing
            base_sku = f"{self.slug[:75].upper()}-CUSTOM"
            sku = base_sku
            suffix = 1
            while ProductVariant.objects.filter(sku=sku).exists():
                sku = f"{base_sku}-{suffix}"
                suffix += 1
            rate = (
                self.category.default_custom_price_per_sqm
                if self.category_id and self.category.default_custom_price_per_sqm
                else Decimal('6.00')
            )
            return ProductVariant.objects.create(
                product=self,
                size="Ушиване по размер",
                sku=sku,
                price=Decimal('0.00'),
                cogs_price=Decimal('0.00'),
                price_per_sqm=rate,
                quantity=99,
                is_in_stock=True,
                is_custom_size=True,
            )
        return existing

    def __str__(self):
        return self.name


class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants')
    size = models.CharField(max_length=50)
    sku = models.CharField(max_length=100, unique=True)
    image = models.ImageField(upload_to='products/', blank=True, null=True, help_text="Снимка на варианта")
    is_custom_size = models.BooleanField(
        default=False,
        verbose_name="Ушиване по размер",
        help_text="Позволява на клиента да въведе собствени размери в сантиметри.",
    )

    # FINANCIALS
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Фиксирана цена (или базова такса при ушиване по размер)")
    cogs_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Cost of Goods Sold")
    price_per_sqm = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name="Цена на кв.м (€)",
        help_text="Използва се за автоматично изчисляване на цената при 'Ушиване по размер'.",
    )

    # INVENTORY
    quantity = models.PositiveIntegerField(default=0)
    is_in_stock = models.BooleanField(default=True)
    low_stock_threshold = models.PositiveIntegerField(default=5)

    # LOGISTICS
    weight = models.DecimalField(max_digits=6, decimal_places=2, help_text="Weight in kg", blank=True, null=True)
    dimensions = models.CharField(max_length=100, help_text="e.g., 200x220x10", blank=True, null=True)

    class Meta:
        ordering = ['is_custom_size', 'id']

    def clean(self):
        super().clean()
        if self.is_custom_size and not self.price_per_sqm and (self.price is None or self.price <= 0):
            raise ValidationError(
                {'price_per_sqm': 'Въведете цена на кв.м (или базова цена по-голяма от 0) за ушиване по размер.'}
            )

    def get_image(self):
        return self.image.url if self.image else None

    def __str__(self):
        return f"{self.product.name} - {self.size} ({self.sku})"


class SiteSettings(models.Model):
    hero_image = models.ImageField(upload_to='site/', blank=True, null=True, help_text="Hero section image")
    hero_title = models.CharField(max_length=255, blank=True, null=True)
    hero_subtitle = models.TextField(blank=True, null=True)

    class Meta:
        verbose_name = "Site Settings"
        verbose_name_plural = "Site Settings"

    def __str__(self):
        return "Site Settings"

    @classmethod
    def get(cls):
        """Always returns the single settings object, creating it if needed."""
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Favorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='favorites'
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='favorited_by'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Любим продукт"
        verbose_name_plural = "Любими продукти"
        unique_together = ('user', 'product')

    def __str__(self):
        return f"{self.user} - {self.product.name}"