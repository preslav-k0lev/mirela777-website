from decimal import Decimal

from django.contrib import messages
from django.shortcuts import redirect, render

from products.models import ProductVariant
from .models import CartProductVariant
from .utils import (
    FREE_SHIPPING_THRESHOLD,
    MAX_CART_ITEM_QTY,
    get_cart_items_and_totals,
    get_or_create_user_cart,
    get_sanitized_session_cart,
    parse_int,
    sync_session_cart_to_user,
)


def cart_detail(request):
    items, subtotal, total_quantity = get_cart_items_and_totals(request)
    remaining_for_free_shipping = max(Decimal('0.00'), FREE_SHIPPING_THRESHOLD - subtotal)
    return render(
        request,
        'carts/cart.html',
        {
            'items': items,
            'subtotal': subtotal,
            'total_quantity': total_quantity,
            'free_shipping_threshold': FREE_SHIPPING_THRESHOLD,
            'remaining_for_free_shipping': remaining_for_free_shipping,
        },
    )


def _set_cart_item_quantity(request, variant_id, quantity):
    if quantity == 0:
        if request.user.is_authenticated:
            cart = sync_session_cart_to_user(request)
            if cart:
                CartProductVariant.objects.filter(
                    cart=cart,
                    product_variant_id=variant_id,
                ).delete()
        else:
            session_cart = get_sanitized_session_cart(request.session)
            session_cart.pop(str(variant_id), None)
            request.session['cart'] = session_cart
            request.session.modified = True
        messages.info(request, 'Артикулът беше премахнат от количката.')
        return redirect('cart')

    variant = ProductVariant.objects.select_related('product').filter(
        pk=variant_id,
        product__is_active=True,
    ).first()
    if variant is None:
        if request.user.is_authenticated:
            cart = sync_session_cart_to_user(request)
            if cart:
                CartProductVariant.objects.filter(
                    cart=cart,
                    product_variant_id=variant_id,
                ).delete()
        else:
            session_cart = get_sanitized_session_cart(request.session)
            session_cart.pop(str(variant_id), None)
            request.session['cart'] = session_cart
            request.session.modified = True
        messages.error(request, 'Избраният продукт вече не е наличен.')
        return redirect('cart')

    if not variant.is_in_stock:
        messages.error(
            request,
            f'"{variant.product.name} ({variant.size})" в момента не е наличен.',
        )
        return redirect('cart')

    if request.user.is_authenticated:
        cart = sync_session_cart_to_user(request) or get_or_create_user_cart(request.user)
        item = CartProductVariant.objects.filter(
            cart=cart,
            product_variant=variant,
        ).first()
        if item:
            item.quantity = quantity
            item.save(update_fields=['quantity'])
        else:
            CartProductVariant.objects.create(
                cart=cart,
                product_variant=variant,
                quantity=quantity,
            )
    else:
        session_cart = get_sanitized_session_cart(request.session)
        session_cart[str(variant.pk)] = quantity
        request.session['cart'] = session_cart
        request.session.modified = True

    messages.success(request, 'Количеството в количката беше обновено.')
    return redirect('cart')


def update_cart(request, variant_id):
    if request.method != 'POST':
        return redirect('cart')

    quantity = parse_int(
        request.POST.get('quantity'),
        default=1,
        minimum=0,
        maximum=MAX_CART_ITEM_QTY,
    )
    return _set_cart_item_quantity(request, variant_id, quantity)


def remove_from_cart(request, variant_id):
    if request.method != 'POST':
        return redirect('cart')

    return _set_cart_item_quantity(request, variant_id, 0)
