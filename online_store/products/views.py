from django.shortcuts import render

from .models import Product, Category


import json
from django.contrib import messages
from django.db.models import Min
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Category, Favorite, Product, ProductVariant


def home(request):
    products = Product.objects.filter(is_active=True).prefetch_related('variants')
    categories = Category.objects.all()
    featured_category = categories.filter(is_featured=True).first() or categories.first()
    other_categories = categories.exclude(pk=featured_category.pk) if featured_category else categories

    context = {
        'products': products,
        'categories': categories,
        'featured_category': featured_category,
        'other_categories': other_categories[:4],
    }
    return render(request, 'products/home.html', context)


def category_detail(request, pk):
    category = get_object_or_404(Category, pk=pk)
    categories = Category.objects.all()

    # Get active products in category
    products_qs = Product.objects.filter(category=category, is_active=True).prefetch_related(
        'variants'
    ).annotate(min_price=Min('variants__price'))

    # Material filtering if provided
    selected_material = request.GET.get('material', '').strip()
    if selected_material:
        products_qs = products_qs.filter(material=selected_material)

    # Sorting
    sort_option = request.GET.get('sort', 'newest')
    if sort_option == 'price_asc':
        products_qs = products_qs.order_by('min_price')
    elif sort_option == 'price_desc':
        products_qs = products_qs.order_by('-min_price')
    elif sort_option == 'name':
        products_qs = products_qs.order_by('name')
    else:  # newest
        products_qs = products_qs.order_by('-created_at')

    # Available materials for filtering
    materials = (
        Product.objects.filter(category=category, is_active=True)
        .exclude(material__isnull=True)
        .exclude(material__exact='')
        .values_list('material', flat=True)
        .distinct()
    )

    context = {
        'category': category,
        'categories': categories,
        'products': products_qs,
        'products_count': products_qs.count(),
        'materials': materials,
        'selected_material': selected_material,
        'sort_option': sort_option,
    }
    return render(request, 'products/category_detail.html', context)


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.prefetch_related('variants', 'discounts'),
        slug=slug,
        is_active=True
    )
    variants = list(product.variants.all())

    # Selected or default variant
    variant_sku = request.GET.get('sku')
    selected_variant = None
    if variant_sku:
        selected_variant = next((v for v in variants if v.sku == variant_sku), None)
    if not selected_variant and variants:
        selected_variant = variants[0]

    # Collect all images from variants for the gallery
    all_media = []
    seen_urls = set()
    for v in variants:
        if v.image and v.image.url not in seen_urls:
            seen_urls.add(v.image.url)
            all_media.append({'image_url': v.image.url, 'alt_text': f"{product.name} - {v.size}"})

    # Related products from same category
    related_products = Product.objects.filter(
        category=product.category, is_active=True
    ).exclude(pk=product.pk).prefetch_related('variants')[:4]

    context = {
        'product': product,
        'variants': variants,
        'selected_variant': selected_variant,
        'all_media': all_media,
        'related_products': related_products,
    }
    return render(request, 'products/product_detail.html', context)


def toggle_favorite(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    is_favorite = False

    session_favorites = request.session.get('favorites', [])
    if not isinstance(session_favorites, list):
        session_favorites = []

    if request.user.is_authenticated:
        fav = Favorite.objects.filter(user=request.user, product=product).first()
        if fav:
            fav.delete()
            is_favorite = False
            if product_id in session_favorites:
                session_favorites.remove(product_id)
        else:
            Favorite.objects.create(user=request.user, product=product)
            is_favorite = True
            if product_id not in session_favorites:
                session_favorites.append(product_id)

        total_favorites = Favorite.objects.filter(user=request.user).count()
    else:
        if product_id in session_favorites:
            session_favorites.remove(product_id)
            is_favorite = False
        else:
            session_favorites.append(product_id)
            is_favorite = True

        total_favorites = len(session_favorites)

    request.session['favorites'] = session_favorites
    request.session.modified = True

    # If AJAX request
    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
        return JsonResponse({
            'success': True,
            'is_favorite': is_favorite,
            'total_favorites': total_favorites,
            'product_id': product_id,
        })

    # Fallback to redirect
    next_url = request.META.get('HTTP_REFERER') or '/'
    return redirect(next_url)


def favorites_list(request):
    favorite_ids = []
    if request.user.is_authenticated:
        favorite_ids = list(request.user.favorites.values_list('product_id', flat=True))
    else:
        favorite_ids = request.session.get('favorites', [])

    favorite_products = Product.objects.filter(
        id__in=favorite_ids,
        is_active=True
    ).prefetch_related('variants')

    context = {
        'favorite_products': favorite_products,
    }
    return render(request, 'products/favorites_list.html', context)


@require_POST
def add_to_cart(request):
    variant_id = request.POST.get('variant_id')
    quantity = int(request.POST.get('quantity', 1))
    if quantity < 1:
        quantity = 1

    variant = get_object_or_404(ProductVariant, pk=variant_id)

    if request.user.is_authenticated:
        from carts.models import Cart, CartProductVariant
        cart, _ = Cart.objects.get_or_create(user=request.user)
        item, created = CartProductVariant.objects.get_or_create(
            cart=cart, product_variant=variant,
            defaults={'quantity': quantity}
        )
        if not created:
            item.quantity += quantity
            item.save()
        total_items = sum(cart.cart_items.values_list('quantity', flat=True))
    else:
        cart = request.session.get('cart', {})
        str_id = str(variant_id)
        cart[str_id] = cart.get(str_id, 0) + quantity
        request.session['cart'] = cart
        request.session.modified = True
        total_items = sum(cart.values())

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'message': f'"{variant.product.name} ({variant.size})" беше добавен в количката.',
            'total_cart_items': total_items,
        })

    messages.success(request, f'"{variant.product.name} ({variant.size})" беше добавен в количката.')
    next_url = request.META.get('HTTP_REFERER') or '/'
    return redirect(next_url)
