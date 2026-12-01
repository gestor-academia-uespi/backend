from django.urls import path

from . import views

app_name = 'area_treinador'

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('alunos/', views.alunos, name='alunos'),
    path('alunos/<int:pk>/', views.aluno_detalhe, name='aluno_detalhe'),
    path('avisos/', views.avisos, name='avisos'),
]
