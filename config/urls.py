"""Rotas principais do projeto.

/admin/       Django Admin (planos, catálogo de exercícios)
/painel/      administrador          /treinador/   treinador (fichas e frequência dentro dele)
/aluno/       aluno                  /entrar/ /sair/ /senha/...   accounts
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('painel/', include('dashboard.urls')),
    path('treinador/fichas/', include('treinos.urls')),
    path('treinador/frequencia/', include('frequencia.urls')),
    path('treinador/', include('area_treinador.urls')),
    path('aluno/', include('area_aluno.urls')),
    path('', include('accounts.urls')),
]
