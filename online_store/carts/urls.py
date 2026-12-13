from django.urls import path
from .views import cart_detail, remove_from_cart, update_cart

urlpatterns = [
    path('', cart_detail, name='cart'),
    path('update/<int:variant_id>/', update_cart, name='cart_update'),
    path('remove/<int:variant_id>/', remove_from_cart, name='cart_remove'),
]
