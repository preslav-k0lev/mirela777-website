from carts.utils import get_cart_count
from .models import Category, Favorite, Product, SiteSettings


def site_settings(request):
    return {'site_settings': SiteSettings.get()}


def store_context(request):
    raw_session_favs = request.session.get('favorites', [])
    if not isinstance(raw_session_favs, list):
        raw_session_favs = []
    session_ids = {
        int(pid) for pid in raw_session_favs if str(pid).isdigit()
    }

    if request.user.is_authenticated:
        db_ids = set(request.user.favorites.values_list('product_id', flat=True))

        # Sync only valid active session favorites to database after login.
        new_ids = session_ids - db_ids
        if new_ids:
            valid_new_ids = set(
                Product.objects.filter(pk__in=new_ids, is_active=True).values_list('pk', flat=True)
            )
            for pid in valid_new_ids:
                Favorite.objects.get_or_create(user=request.user, product_id=pid)
            db_ids |= valid_new_ids

        favorite_ids = db_ids
        request.session['favorites'] = list(favorite_ids)
    else:
        favorite_ids = session_ids

    return {
        'favorite_ids': favorite_ids,
        'favorites_count': len(favorite_ids),
        'cart_count': get_cart_count(request),
        'nav_categories': Category.objects.all(),
    }
