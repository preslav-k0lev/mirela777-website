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
        ("size", "sku", "is_custom_size"),
        ("image", "image_preview"),
        ("price", "price_per_sqm", "cogs_price"),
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
    list_display = ("__str__", "image_preview", "product", "size", "is_custom_size", "price", "price_per_sqm", "quantity", "is_in_stock")
    list_filter = ("is_custom_size", "is_in_stock", "product__category")
    search_fields = ("sku", "product__name", "size")
    readonly_fields = ("image_preview",)
    fieldsets = (
        ("Variant info", {
            "fields": ("product", "size", "sku", "is_custom_size", "image", "image_preview"),
        }),
        ("Pricing", {
            "fields": ("price", "price_per_sqm", "cogs_price"),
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
    list_display = ("name", "category", "allow_custom_size", "is_active", "created_at", "updated_at")
    list_filter = ("allow_custom_size", "is_active", "category")
    list_editable = ("allow_custom_size",)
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
            "fields": ("material", "pillow_cases", "allow_custom_size"),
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

    def save_model(self, request, obj, form, change):
        if not change and obj.category_id and obj.category.allow_custom_size and not obj.allow_custom_size:
            obj.allow_custom_size = True
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        obj = form.instance
        if obj.allow_custom_size:
            obj.sync_custom_variant()
        elif change and "allow_custom_size" in form.changed_data:
            obj.variants.filter(is_custom_size=True).update(is_in_stock=False)


# ──────────────────────────────────────────────
# Category
# ──────────────────────────────────────────────

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "image_preview", "is_featured", "allow_custom_size", "default_custom_price_per_sqm")
    list_editable = ("is_featured", "allow_custom_size")
    search_fields = ("name",)
    fields = ("name", "image", "image_preview", "is_featured", "allow_custom_size", "default_custom_price_per_sqm")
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
