from django.urls import path
from .views import cart_detail, remove_from_cart, update_cart

urlpatterns = [
    path('', cart_detail, name='cart'),
    path('update/<str:item_key>/', update_cart, name='cart_update'),
    path('remove/<str:item_key>/', remove_from_cart, name='cart_remove'),
]
