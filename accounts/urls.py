from django.urls import path

from . import views

# 'app_name' permite chamar as rotas pelo nome com namespace, ex.: {% url 'accounts:home' %}
app_name = 'accounts'

urlpatterns = [
    # Página inicial pública (a tela de login entra na Fase 1).
    path('', views.home, name='home'),
]
