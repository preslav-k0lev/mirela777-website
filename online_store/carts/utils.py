from decimal import Decimal

from django.db import transaction

from products.custom_sizing import (
    CustomSizeValidationError,
    calculate_custom_unit_price,
    format_custom_size_lines,
    parse_and_calculate_custom_size,
)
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


def get_sanitized_session_custom_cart(session):
    """Return a clean {item_key: {variant_id, quantity, custom_dimensions}} dict."""
    raw = session.get('custom_cart', {})
    if not isinstance(raw, dict):
        session['custom_cart'] = {}
        session.modified = True
        return {}

    cleaned = {}
    dirty = False
    for raw_key, entry in raw.items():
        if (
            not isinstance(raw_key, str)
            or not raw_key.startswith('c_')
            or len(raw_key) > 32
            or not raw_key[2:].isalnum()
            or not isinstance(entry, dict)
        ):
            dirty = True
            continue
        vid = parse_int(entry.get('variant_id'), minimum=1)
        qty = parse_int(entry.get('quantity'), minimum=1, maximum=MAX_CART_ITEM_QTY)
        dims = entry.get('custom_dimensions')
        if vid is None or qty is None or not isinstance(dims, dict):
            dirty = True
            continue
        if vid != entry.get('variant_id') or qty != entry.get('quantity'):
            dirty = True
        cleaned[raw_key] = {
            'variant_id': vid,
            'quantity': qty,
            'custom_dimensions': dims,
        }

    if dirty:
        session['custom_cart'] = cleaned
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
    """Merge anonymous session cart items (standard and custom) into the user's DB cart."""
    if not request.user.is_authenticated:
        return None

    session_cart = get_sanitized_session_cart(request.session)
    session_custom_cart = get_sanitized_session_custom_cart(request.session)
    if not session_cart and not session_custom_cart:
        return Cart.objects.filter(user=request.user).order_by('id').first()

    cart = get_or_create_user_cart(request.user)

    if session_cart:
        variant_ids = [int(vid) for vid in session_cart]
        variants = ProductVariant.objects.filter(
            pk__in=variant_ids,
            product__is_active=True,
        )
        for variant in variants:
            qty = session_cart.get(str(variant.pk), 0)
            if qty < 1:
                continue
            item = CartProductVariant.objects.filter(
                cart=cart,
                product_variant=variant,
                custom_dimensions__isnull=True,
            ).first()
            if item:
                item.quantity = min(MAX_CART_ITEM_QTY, item.quantity + qty)
                item.save(update_fields=['quantity'])
            else:
                CartProductVariant.objects.create(
                    cart=cart,
                    product_variant=variant,
                    quantity=qty,
                )
        request.session.pop('cart', None)
        request.session.modified = True

    if session_custom_cart:
        custom_variant_ids = {entry['variant_id'] for entry in session_custom_cart.values()}
        variants_by_id = {
            v.pk: v
            for v in ProductVariant.objects.filter(
                pk__in=custom_variant_ids,
                product__is_active=True,
                is_custom_size=True,
            )
        }
        existing_custom_items = list(
            CartProductVariant.objects.filter(
                cart=cart,
                custom_dimensions__isnull=False,
            )
        )
        for entry in session_custom_cart.values():
            variant = variants_by_id.get(entry['variant_id'])
            if variant is None:
                continue
            try:
                normalized_dims, unit_price = parse_and_calculate_custom_size(
                    entry['custom_dimensions'],
                    variant,
                )
            except CustomSizeValidationError:
                continue
            qty = entry['quantity']
            matched = next(
                (
                    ci for ci in existing_custom_items
                    if ci.product_variant_id == variant.pk and ci.custom_dimensions == normalized_dims
                ),
                None,
            )
            if matched:
                matched.quantity = min(MAX_CART_ITEM_QTY, matched.quantity + qty)
                matched.custom_unit_price = unit_price
                matched.save(update_fields=['quantity', 'custom_unit_price'])
            else:
                created_item = CartProductVariant.objects.create(
                    cart=cart,
                    product_variant=variant,
                    quantity=qty,
                    custom_dimensions=normalized_dims,
                    custom_unit_price=unit_price,
                )
                existing_custom_items.append(created_item)
        request.session.pop('custom_cart', None)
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

    total = 0
    session_cart = get_sanitized_session_cart(request.session)
    if session_cart:
        valid_ids = ProductVariant.objects.filter(
            pk__in=[int(k) for k in session_cart],
            product__is_active=True,
        ).values_list('pk', flat=True)
        total += sum(session_cart[str(pk)] for pk in valid_ids)

    session_custom_cart = get_sanitized_session_custom_cart(request.session)
    if session_custom_cart:
        valid_custom_ids = set(
            ProductVariant.objects.filter(
                pk__in={e['variant_id'] for e in session_custom_cart.values()},
                product__is_active=True,
                is_custom_size=True,
            ).values_list('pk', flat=True)
        )
        total += sum(
            e['quantity']
            for e in session_custom_cart.values()
            if e['variant_id'] in valid_custom_ids
        )

    return total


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
                if item.custom_dimensions:
                    unit_price = calculate_custom_unit_price(variant, item.custom_dimensions)
                    if unit_price <= 0 and item.custom_unit_price:
                        unit_price = item.custom_unit_price
                    items.append({
                        'variant': variant,
                        'quantity': item.quantity,
                        'unit_price': unit_price,
                        'line_total': unit_price * item.quantity,
                        'id': f'ci_{item.pk}',
                        'is_custom_size': True,
                        'custom_dimensions': item.custom_dimensions,
                        'custom_lines': format_custom_size_lines(item.custom_dimensions),
                    })
                else:
                    items.append({
                        'variant': variant,
                        'quantity': item.quantity,
                        'unit_price': variant.price,
                        'line_total': variant.price * item.quantity,
                        'id': variant.pk,
                        'is_custom_size': False,
                        'custom_dimensions': None,
                        'custom_lines': [],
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
                    'is_custom_size': False,
                    'custom_dimensions': None,
                    'custom_lines': [],
                })
            # Drop stale variant IDs that no longer exist or were deactivated.
            if set(valid_map.keys()) != set(session_cart.keys()):
                request.session['cart'] = valid_map
                request.session.modified = True

        session_custom_cart = get_sanitized_session_custom_cart(request.session)
        if session_custom_cart:
            variants_by_id = {
                v.pk: v
                for v in ProductVariant.objects.filter(
                    pk__in={e['variant_id'] for e in session_custom_cart.values()},
                    product__is_active=True,
                    is_custom_size=True,
                ).select_related('product')
            }
            valid_custom_map = {}
            for item_key, entry in session_custom_cart.items():
                variant = variants_by_id.get(entry['variant_id'])
                if variant is None:
                    continue
                dims = entry['custom_dimensions']
                unit_price = calculate_custom_unit_price(variant, dims)
                if unit_price <= 0:
                    continue
                qty = entry['quantity']
                valid_custom_map[item_key] = entry
                items.append({
                    'variant': variant,
                    'quantity': qty,
                    'unit_price': unit_price,
                    'line_total': unit_price * qty,
                    'id': item_key,
                    'is_custom_size': True,
                    'custom_dimensions': dims,
                    'custom_lines': format_custom_size_lines(dims),
                })
            if set(valid_custom_map.keys()) != set(session_custom_cart.keys()):
                request.session['custom_cart'] = valid_custom_map
                request.session.modified = True

    subtotal = sum((row['line_total'] for row in items), Decimal('0.00'))
    total_quantity = sum(row['quantity'] for row in items)
    return items, subtotal, total_quantity
