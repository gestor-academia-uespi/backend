from django.urls import path

from . import views

app_name = 'treinos'

urlpatterns = [
    path('', views.lista, name='lista'),
    path('aluno/<int:aluno_pk>/nova/', views.nova, name='nova'),
    path('<int:pk>/', views.detalhe, name='detalhe'),
    path('<int:pk>/editar/', views.editar, name='editar'),
    path('<int:pk>/renovar/', views.renovar, name='renovar'),
]
