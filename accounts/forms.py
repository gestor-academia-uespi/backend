from django import forms
from django.contrib.auth import authenticate

from .models import Usuario


class LoginForm(forms.Form):
    """Login por e-mail e senha (RF01)."""

    email = forms.EmailField(
        label='E-mail',
        widget=forms.EmailInput(attrs={'autocomplete': 'email', 'autofocus': True,
                                       'placeholder': 'voce@exemplo.com'}),
    )
    senha = forms.CharField(
        label='Senha',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}),
    )

    def __init__(self, *args, requisicao=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.requisicao = requisicao
        self.usuario = None

    def clean(self):
        dados = super().clean()
        email, senha = dados.get('email'), dados.get('senha')
        if not email or not senha:
            return dados

        # Procura sem diferenciar maiúsculas de minúsculas, para "Ana@x.com" entrar como "ana@x.com".
        existente = Usuario.objects.filter(email__iexact=email).first()
        usuario = authenticate(
            self.requisicao, email=existente.email if existente else email, password=senha)
        if usuario is None:
            # authenticate() devolve None para usuário inativo. Só avisamos que a conta está
            # inativa depois de conferir a senha, para não revelar que um e-mail existe.
            if existente and not existente.is_active and existente.check_password(senha):
                raise forms.ValidationError(
                    'Esta conta está inativa. Procure a recepção da academia.', code='inactive')
            raise forms.ValidationError('E-mail ou senha incorretos.', code='invalid_login')
        self.usuario = usuario
        return dados
