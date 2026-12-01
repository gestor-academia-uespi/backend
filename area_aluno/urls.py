from django.urls import path

from . import views

app_name = 'area_aluno'

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('acesso-bloqueado/', views.bloqueado, name='bloqueado'),
    path('ficha/', views.ficha, name='ficha'),
    path('fichas/<int:pk>/', views.ficha_anterior, name='ficha_anterior'),
    path('historico/', views.historico, name='historico'),
    path('dados/', views.dados, name='dados'),
]
