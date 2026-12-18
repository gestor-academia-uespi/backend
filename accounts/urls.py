from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

# 'app_name' permite chamar as rotas pelo nome com namespace, ex.: {% url 'accounts:home' %}
app_name = 'accounts'

urlpatterns = [
    path('', views.home, name='home'),

    # Login, logout e redirecionamento por perfil (RF01)
    path('entrar/', views.entrar, name='entrar'),
    path('sair/', views.sair, name='sair'),
    path('inicio/', views.inicio, name='inicio'),
    path('termo-lgpd/', views.termo_lgpd, name='termo_lgpd'),

    # Recuperação de senha por e-mail (recursos nativos do Django)
    path('senha/recuperar/', auth_views.PasswordResetView.as_view(
        template_name='registration/senha_recuperar.html',
        email_template_name='registration/senha_email.txt',
        subject_template_name='registration/senha_assunto.txt',
        success_url=reverse_lazy('accounts:senha_recuperar_enviado'),
    ), name='senha_recuperar'),
    path('senha/recuperar/enviado/', auth_views.PasswordResetDoneView.as_view(
        template_name='registration/senha_recuperar_enviado.html',
    ), name='senha_recuperar_enviado'),
    path('senha/redefinir/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='registration/senha_redefinir.html',
        success_url=reverse_lazy('accounts:senha_redefinir_concluido'),
    ), name='senha_redefinir'),
    path('senha/redefinir/concluido/', auth_views.PasswordResetCompleteView.as_view(
        template_name='registration/senha_redefinir_concluido.html',
    ), name='senha_redefinir_concluido'),

    # Troca de senha de quem já está logado
    path('senha/alterar/', auth_views.PasswordChangeView.as_view(
        template_name='registration/senha_alterar.html',
        success_url=reverse_lazy('accounts:senha_alterar_concluido'),
    ), name='senha_alterar'),
    path('senha/alterar/concluido/', auth_views.PasswordChangeDoneView.as_view(
        template_name='registration/senha_alterar_concluido.html',
    ), name='senha_alterar_concluido'),
]
