from .models import Category, Favorite, SiteSettings


def site_settings(request):
    return {'site_settings': SiteSettings.get()}


def store_context(request):
    favorite_ids = set()

    if request.user.is_authenticated:
        db_ids = set(request.user.favorites.values_list('product_id', flat=True))
        session_ids = set(request.session.get('favorites', []))

        # Sync session favorites to database if user just logged in
        new_ids = session_ids - db_ids
        for pid in new_ids:
            Favorite.objects.get_or_create(user=request.user, product_id=pid)

        favorite_ids = db_ids | session_ids
        request.session['favorites'] = list(favorite_ids)
    else:
        favorite_ids = set(request.session.get('favorites', []))

    return {
        'favorite_ids': favorite_ids,
        'favorites_count': len(favorite_ids),
        'nav_categories': Category.objects.all(),
    }

