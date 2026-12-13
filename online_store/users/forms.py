from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordResetForm,
    SetPasswordForm,
    UserCreationForm,
)

User = get_user_model()


def _configure_field(field, *, label=None, widget_cls=None, attrs=None):
    """Apply consistent storefront classes, labels, and HTML input attributes."""
    if label is not None:
        field.label = label
    if widget_cls is not None:
        existing_attrs = field.widget.attrs.copy()
        field.widget = widget_cls(attrs=existing_attrs)
    merged = {'class': 'form-control auth-input'}
    if attrs:
        merged.update(attrs)
    field.widget.attrs.update(merged)


class LoginForm(AuthenticationForm):
    error_messages = {
        'invalid_login': 'Невалиден имейл адрес или парола. Моля, опитайте отново.',
        'inactive': 'Този профил е деактивиран.',
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _configure_field(
            self.fields['username'],
            label='Имейл адрес',
            widget_cls=forms.EmailInput,
            attrs={
                'autocomplete': 'username',
                'spellcheck': 'false',
                'autocapitalize': 'none',
                'autocorrect': 'off',
                'enterkeyhint': 'next',
                'placeholder': 'name@example.com',
            },
        )
        _configure_field(
            self.fields['password'],
            label='Парола',
            attrs={
                'autocomplete': 'current-password',
                'enterkeyhint': 'done',
                'placeholder': '••••••••',
            },
        )


class RegisterForm(UserCreationForm):
    email = forms.EmailField(label='Имейл адрес', max_length=100)

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'username', 'email', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _configure_field(
            self.fields['first_name'],
            label='Име',
            attrs={
                'autocomplete': 'given-name',
                'enterkeyhint': 'next',
                'placeholder': 'Напр. Мария',
            },
        )
        _configure_field(
            self.fields['last_name'],
            label='Фамилия',
            attrs={
                'autocomplete': 'family-name',
                'enterkeyhint': 'next',
                'placeholder': 'Напр. Иванова',
            },
        )
        _configure_field(
            self.fields['username'],
            label='Потребителско име',
            attrs={
                'autocomplete': 'username',
                'spellcheck': 'false',
                'autocapitalize': 'none',
                'autocorrect': 'off',
                'enterkeyhint': 'next',
                'placeholder': 'maria_ivanova',
            },
        )
        _configure_field(
            self.fields['email'],
            label='Имейл адрес',
            attrs={
                'autocomplete': 'email',
                'spellcheck': 'false',
                'autocapitalize': 'none',
                'autocorrect': 'off',
                'enterkeyhint': 'next',
                'placeholder': 'name@example.com',
            },
        )
        _configure_field(
            self.fields['password1'],
            label='Парола',
            attrs={
                'autocomplete': 'new-password',
                'minlength': '8',
                'enterkeyhint': 'next',
                'placeholder': 'Минимум 8 символа',
                'aria-describedby': 'id_password1_rules',
            },
        )
        _configure_field(
            self.fields['password2'],
            label='Потвърди парола',
            attrs={
                'autocomplete': 'new-password',
                'minlength': '8',
                'enterkeyhint': 'done',
                'placeholder': 'Повторете паролата',
            },
        )

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Този имейл адрес вече е регистриран.')
        return email


class StyledPasswordResetForm(PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _configure_field(
            self.fields['email'],
            label='Имейл адрес',
            attrs={
                'autocomplete': 'email',
                'spellcheck': 'false',
                'autocapitalize': 'none',
                'autocorrect': 'off',
                'enterkeyhint': 'done',
                'placeholder': 'name@example.com',
            },
        )


class StyledSetPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _configure_field(
            self.fields['new_password1'],
            label='Нова парола',
            attrs={
                'autocomplete': 'new-password',
                'minlength': '8',
                'enterkeyhint': 'next',
                'placeholder': 'Минимум 8 символа',
                'aria-describedby': 'id_new_password1_rules',
            },
        )
        _configure_field(
            self.fields['new_password2'],
            label='Потвърди новата парола',
            attrs={
                'autocomplete': 'new-password',
                'minlength': '8',
                'enterkeyhint': 'done',
                'placeholder': 'Повторете новата парола',
            },
        )
