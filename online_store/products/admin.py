from django.contrib import admin
from django.utils.html import format_html
from django.utils.text import slugify

from .models import Category, Discount, Favorite, Product, ProductVariant, SiteSettings


# ──────────────────────────────────────────────
# Inlines
# ──────────────────────────────────────────────

class ProductVariantInline(admin.StackedInline):
    model = ProductVariant
    extra = 1
    show_change_link = True
    fields = (
        ("size", "sku"),
        ("image", "image_preview"),
        ("price", "cogs_price"),
        ("quantity", "is_in_stock", "low_stock_threshold"),
        ("weight", "dimensions"),
    )
    readonly_fields = ("image_preview",)

    def image_preview(self, obj):
        if obj and obj.image:
            return format_html(
                '<img src="{}" style="width: 55px; height: 55px; object-fit: cover; border-radius: 4px; box-shadow: 0 1px 3px rgba(0,0,0,0.15);" />',
                obj.image.url
            )
        return "-"
    image_preview.short_description = "Преглед на снимка"


# ──────────────────────────────────────────────
# ProductVariant (standalone, with its media)
# ──────────────────────────────────────────────

@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ("__str__", "image_preview", "product", "size", "sku", "price", "quantity", "is_in_stock")
    list_filter = ("is_in_stock", "product__category")
    search_fields = ("sku", "product__name", "size")
    readonly_fields = ("image_preview",)
    fieldsets = (
        ("Variant info", {
            "fields": ("product", "size", "sku", "image", "image_preview"),
        }),
        ("Pricing", {
            "fields": ("price", "cogs_price"),
        }),
        ("Inventory", {
            "fields": ("quantity", "is_in_stock", "low_stock_threshold"),
        }),
        ("Logistics", {
            "fields": ("weight", "dimensions"),
            "classes": ("collapse",),
        }),
    )

    def image_preview(self, obj):
        if obj and obj.image:
            return format_html(
                '<img src="{}" style="width: 50px; height: 50px; object-fit: cover; border-radius: 4px;" />',
                obj.image.url
            )
        return "-"
    image_preview.short_description = "Снимка"


# ──────────────────────────────────────────────
# Product (with variants inline)
# ──────────────────────────────────────────────

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "is_active", "created_at", "updated_at")
    list_filter = ("is_active", "category")
    search_fields = ("name", "slug", "tags")
    prepopulated_fields = {"slug": ("name",)}
    filter_horizontal = ("discounts",)
    readonly_fields = ("created_at", "updated_at")
    inlines = [ProductVariantInline]

    fieldsets = (
        ("Basic info", {
            "fields": ("name", "title", "slug", "category", "description"),
        }),
        ("Details", {
            "fields": ("material", "pillow_cases"),
        }),
        ("Discounts", {
            "fields": ("discounts",),
        }),
        ("SEO / Meta", {
            "fields": ("meta_title", "meta_description", "tags"),
            "classes": ("collapse",),
        }),
        ("Control", {
            "fields": ("is_active", "created_at", "updated_at"),
        }),
    )


# ──────────────────────────────────────────────
# Category
# ──────────────────────────────────────────────

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "image_preview", "is_featured")
    list_editable = ("is_featured",)
    search_fields = ("name",)
    fields = ("name", "image", "image_preview", "is_featured")
    readonly_fields = ("image_preview",)

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width: 60px; height: 60px; object-fit: cover; border-radius: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.2);" />',
                obj.image.url
            )
        return "Няма снимка"
    image_preview.short_description = "Снимка"


# ──────────────────────────────────────────────
# Discount
# ──────────────────────────────────────────────

@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    list_display = ("promocode", "value", "is_percent", "is_active", "is_for_whole_order")
    list_filter = ("is_active", "is_percent", "is_for_whole_order")
    search_fields = ("promocode",)


# ──────────────────────────────────────────────
# Favorite
# ──────────────────────────────────────────────

@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__email", "product__name")


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        ("Hero Section", {
            "fields": ("hero_image", "hero_title", "hero_subtitle"),
        }),
    )

    def has_add_permission(self, request):
        # Only one settings object allowed
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
