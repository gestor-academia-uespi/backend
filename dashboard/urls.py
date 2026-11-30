from django.urls import path

from . import views

# Os templates em templates/dashboard/ chamam estas rotas pelo nome, ex.: {% url 'dashboard:alunos' %}
app_name = 'dashboard'

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('alunos/', views.alunos, name='alunos'),
    path('matriculas/', views.matriculas, name='matriculas'),
    path('financeiro/', views.financeiro, name='financeiro'),
    path('treinos/', views.treinos, name='treinos'),
    path('produtos/', views.produtos, name='produtos'),
    path('relatorios/', views.relatorios, name='relatorios'),
    path('configuracoes/', views.configuracoes, name='configuracoes'),
]
