from decimal import Decimal

from django.db import transaction

from products.models import ProductVariant
from .models import Cart, CartProductVariant

MAX_CART_ITEM_QTY = 99
FREE_SHIPPING_THRESHOLD = Decimal('100.00')


def parse_int(value, default=None, minimum=None, maximum=None):
    """Safely parse an integer within optional inclusive bounds."""
    if value is None or isinstance(value, bool):
        return default
    try:
        parsed = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    if minimum is not None:
        parsed = max(minimum, parsed)
    if maximum is not None:
        parsed = min(maximum, parsed)
    return parsed


def get_sanitized_session_cart(session):
    """Return a clean {str(variant_id): int_qty} dict from session data."""
    raw = session.get('cart', {})
    if not isinstance(raw, dict):
        session['cart'] = {}
        session.modified = True
        return {}

    cleaned = {}
    dirty = False
    for raw_key, raw_qty in raw.items():
        vid = parse_int(raw_key, minimum=1)
        qty = parse_int(raw_qty, minimum=1, maximum=MAX_CART_ITEM_QTY)
        if vid is None or qty is None:
            dirty = True
            continue
        str_vid = str(vid)
        if str_vid != raw_key or qty != raw_qty:
            dirty = True
        cleaned[str_vid] = min(MAX_CART_ITEM_QTY, cleaned.get(str_vid, 0) + qty)

    if dirty:
        session['cart'] = cleaned
        session.modified = True
    return cleaned


def get_or_create_user_cart(user):
    """Return the user's primary cart without failing if duplicate rows exist."""
    cart = Cart.objects.filter(user=user).order_by('id').first()
    if cart is None:
        cart = Cart.objects.create(user=user)
    return cart


@transaction.atomic
def sync_session_cart_to_user(request):
    """Merge anonymous session cart items into the authenticated user's DB cart."""
    if not request.user.is_authenticated:
        return None

    session_cart = get_sanitized_session_cart(request.session)
    if not session_cart:
        return Cart.objects.filter(user=request.user).order_by('id').first()

    cart = get_or_create_user_cart(request.user)
    variant_ids = [int(vid) for vid in session_cart]
    variants = ProductVariant.objects.filter(
        pk__in=variant_ids,
        product__is_active=True,
    )

    for variant in variants:
        qty = session_cart.get(str(variant.pk), 0)
        if qty < 1:
            continue
        item, created = CartProductVariant.objects.get_or_create(
            cart=cart,
            product_variant=variant,
            defaults={'quantity': qty},
        )
        if not created:
            item.quantity = min(MAX_CART_ITEM_QTY, item.quantity + qty)
            item.save(update_fields=['quantity'])

    request.session.pop('cart', None)
    request.session.modified = True
    return cart


def get_cart_count(request):
    """Return total quantity of valid items in the current user's or session cart."""
    if request.user.is_authenticated:
        cart = sync_session_cart_to_user(request)
        if not cart:
            return 0
        quantities = cart.cart_items.filter(
            product_variant__product__is_active=True,
        ).values_list('quantity', flat=True)
        return sum(quantities)

    session_cart = get_sanitized_session_cart(request.session)
    if not session_cart:
        return 0
    valid_ids = ProductVariant.objects.filter(
        pk__in=[int(k) for k in session_cart],
        product__is_active=True,
    ).values_list('pk', flat=True)
    return sum(session_cart[str(pk)] for pk in valid_ids)


def get_cart_items_and_totals(request):
    """Return (items_list, subtotal, total_quantity) for cart rendering."""
    items = []
    if request.user.is_authenticated:
        cart = sync_session_cart_to_user(request)
        if cart:
            db_items = cart.cart_items.filter(
                product_variant__product__is_active=True,
            ).select_related('product_variant__product')
            for item in db_items:
                variant = item.product_variant
                items.append({
                    'variant': variant,
                    'quantity': item.quantity,
                    'unit_price': variant.price,
                    'line_total': variant.price * item.quantity,
                    'id': variant.pk,
                })
    else:
        session_cart = get_sanitized_session_cart(request.session)
        if session_cart:
            variants = ProductVariant.objects.filter(
                pk__in=[int(k) for k in session_cart],
                product__is_active=True,
            ).select_related('product')
            valid_map = {}
            for variant in variants:
                qty = session_cart[str(variant.pk)]
                valid_map[str(variant.pk)] = qty
                items.append({
                    'variant': variant,
                    'quantity': qty,
                    'unit_price': variant.price,
                    'line_total': variant.price * qty,
                    'id': variant.pk,
                })
            # Drop stale variant IDs that no longer exist or were deactivated.
            if set(valid_map.keys()) != set(session_cart.keys()):
                request.session['cart'] = valid_map
                request.session.modified = True

    subtotal = sum((row['line_total'] for row in items), Decimal('0.00'))
    total_quantity = sum(row['quantity'] for row in items)
    return items, subtotal, total_quantity
