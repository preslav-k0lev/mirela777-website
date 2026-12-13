from django.contrib import messages
from django.contrib.auth import login
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import FormView

from carts.utils import sync_session_cart_to_user
from .forms import LoginForm, RegisterForm


class RegisterFormView(FormView):
    template_name = 'registration/register.html'
    form_class = RegisterForm
    success_url = reverse_lazy('login')

    def form_valid(self, form):
        form.save()
        messages.success(
            self.request,
            'Профилът ви беше създаден успешно. Вече можете да влезете.',
        )
        return super().form_valid(form)


class LoginFormView(FormView):
    template_name = 'registration/login.html'
    form_class = LoginForm
    success_url = reverse_lazy('products')

    def get_success_url(self):
        next_url = self.request.POST.get('next') or self.request.GET.get('next')
        if next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return next_url
        return super().get_success_url()

    def form_valid(self, form):
        login(self.request, form.get_user())
        sync_session_cart_to_user(self.request)
        messages.success(self.request, 'Успешно влязохте в профила си.')
        return super().form_valid(form)
