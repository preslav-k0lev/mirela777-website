from django.contrib.auth import views as auth_views
from django.urls import path

from .forms import StyledPasswordResetForm, StyledSetPasswordForm
from .views import LoginFormView, RegisterFormView

urlpatterns = [
    path('register/', RegisterFormView.as_view(template_name='registration/register.html'), name='register'),
    path('login/', LoginFormView.as_view(template_name='registration/login.html'), name='login'),
    # Paths mirror django.contrib.auth.urls (also included under /auth/) so reverse() and
    # resolution both land on these styled views instead of the unstyled defaults.
    path(
        'password_reset/',
        auth_views.PasswordResetView.as_view(form_class=StyledPasswordResetForm),
        name='password_reset',
    ),
    path(
        'password_reset/done/',
        auth_views.PasswordResetDoneView.as_view(),
        name='password_reset_done',
    ),
    path(
        'reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(form_class=StyledSetPasswordForm),
        name='password_reset_confirm',
    ),
    path(
        'reset/done/',
        auth_views.PasswordResetCompleteView.as_view(),
        name='password_reset_complete',
    ),
]
