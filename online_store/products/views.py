import uuid

from carts.models import CartProductVariant
from carts.utils import (
    MAX_CART_ITEM_QTY,
    get_cart_count,
    get_or_create_user_cart,
    get_sanitized_session_cart,
    get_sanitized_session_custom_cart,
    parse_int,
    sync_session_cart_to_user,
)
from django.contrib import messages
from django.db.models import Min, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from .custom_sizing import CustomSizeValidationError, parse_and_calculate_custom_size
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
    ).annotate(min_price=Min('variants__price', filter=Q(variants__is_custom_size=False)))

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
    variants = [
        v for v in product.variants.all()
        if not (v.is_custom_size and not v.is_in_stock)
    ]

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

def textiles_guide(request):
    return render(request, 'products/textiles_guide.html')


def _safe_referer_or(request, fallback='/'):
    referer = request.META.get('HTTP_REFERER', '')
    if referer and url_has_allowed_host_and_scheme(
        referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return referer
    return fallback


def add_to_cart(request):
    if request.method != 'POST':
        return redirect(_safe_referer_or(request, '/'))

    is_ajax = (
        request.headers.get('x-requested-with') == 'XMLHttpRequest'
        or 'application/json' in request.headers.get('Accept', '')
    )

    variant_id = parse_int(request.POST.get('variant_id'), minimum=1)
    quantity = parse_int(
        request.POST.get('quantity'),
        default=1,
        minimum=1,
        maximum=MAX_CART_ITEM_QTY,
    )

    variant = (
        ProductVariant.objects.select_related('product')
        .filter(pk=variant_id, product__is_active=True)
        .first()
        if variant_id
        else None
    )
    if variant is None:
        error_msg = 'Моля, изберете валиден размер на продукта.'
        if is_ajax:
            return JsonResponse({'success': False, 'message': error_msg}, status=400)
        messages.error(request, error_msg)
        return redirect(_safe_referer_or(request, '/'))

    if not variant.is_in_stock:
        error_msg = f'"{variant.product.name} ({variant.size})" в момента е изчерпан.'
        if is_ajax:
            return JsonResponse({'success': False, 'message': error_msg}, status=400)
        messages.error(request, error_msg)
        return redirect(_safe_referer_or(request, '/'))

    if variant.is_custom_size:
        try:
            custom_dimensions, custom_unit_price = parse_and_calculate_custom_size(request.POST, variant)
        except CustomSizeValidationError as exc:
            error_msg = str(exc)
            if is_ajax:
                return JsonResponse({'success': False, 'message': error_msg}, status=400)
            messages.error(request, error_msg)
            return redirect(_safe_referer_or(request, '/'))

        if request.user.is_authenticated:
            cart = sync_session_cart_to_user(request) or get_or_create_user_cart(request.user)
            existing_item = None
            for candidate in CartProductVariant.objects.filter(
                cart=cart,
                product_variant=variant,
                custom_dimensions__isnull=False,
            ):
                if candidate.custom_dimensions == custom_dimensions:
                    existing_item = candidate
                    break
            if existing_item:
                existing_item.quantity = min(MAX_CART_ITEM_QTY, existing_item.quantity + quantity)
                existing_item.custom_unit_price = custom_unit_price
                existing_item.save(update_fields=['quantity', 'custom_unit_price'])
            else:
                CartProductVariant.objects.create(
                    cart=cart,
                    product_variant=variant,
                    quantity=quantity,
                    custom_dimensions=custom_dimensions,
                    custom_unit_price=custom_unit_price,
                )
        else:
            custom_cart = get_sanitized_session_custom_cart(request.session)
            matched_key = None
            for key, entry in custom_cart.items():
                if entry['variant_id'] == variant.pk and entry['custom_dimensions'] == custom_dimensions:
                    matched_key = key
                    break
            if matched_key:
                custom_cart[matched_key]['quantity'] = min(
                    MAX_CART_ITEM_QTY,
                    custom_cart[matched_key]['quantity'] + quantity,
                )
            else:
                new_key = f"c_{uuid.uuid4().hex[:12]}"
                custom_cart[new_key] = {
                    'variant_id': variant.pk,
                    'quantity': quantity,
                    'custom_dimensions': custom_dimensions,
                }
            request.session['custom_cart'] = custom_cart
            request.session.modified = True
    else:
        if request.user.is_authenticated:
            cart = sync_session_cart_to_user(request) or get_or_create_user_cart(request.user)
            item = CartProductVariant.objects.filter(
                cart=cart,
                product_variant=variant,
                custom_dimensions__isnull=True,
            ).first()
            if item:
                item.quantity = min(MAX_CART_ITEM_QTY, item.quantity + quantity)
                item.save(update_fields=['quantity'])
            else:
                CartProductVariant.objects.create(
                    cart=cart,
                    product_variant=variant,
                    quantity=quantity,
                )
        else:
            cart = get_sanitized_session_cart(request.session)
            str_id = str(variant.pk)
            cart[str_id] = min(MAX_CART_ITEM_QTY, cart.get(str_id, 0) + quantity)
            request.session['cart'] = cart
            request.session.modified = True

    total_items = get_cart_count(request)
    success_msg = f'"{variant.product.name} ({variant.size})" беше добавен в количката.'
    if is_ajax:
        return JsonResponse({
            'success': True,
            'message': success_msg,
            'total_cart_items': total_items,
        })

    messages.success(request, success_msg)
    return redirect(_safe_referer_or(request, '/'))


def textile_supply(request):
    return render(request, "products/textile_supply.html")