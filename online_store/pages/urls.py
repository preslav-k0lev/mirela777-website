from django.urls import path

#
from .views import (
    #     add_to_cart,
    #     category_detail,
    #     favorites_list,
    #     textiles_guide,
    #     home,
    #     product_detail,
    #     toggle_favorite,
    privacy_policy,
    general_conditions
)

#

urlpatterns = [
#     path('', home, name='products'),
#     path('category/<int:pk>/', category_detail, name='category_detail'),
#     path('product/<slug:slug>/', product_detail, name='product_detail'),
#     path('favorites/', favorites_list, name='favorites_list'),
#     path('textiles-guide/', textiles_guide, name='textiles_guide'),
#     path('favorites/toggle/<int:product_id>/', toggle_favorite, name='toggle_favorite'),
#     path('cart/add/', add_to_cart, name='add_to_cart'),
      path('privacy-policy/', privacy_policy, name='privacy_policy'),
      path('general-conditions/', general_conditions, name='general_conditions'),
]



# !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
# GOT FROM PRODUCTS URLS