from django.urls import path

from . import views

app_name = 'frequencia'

urlpatterns = [
    path('', views.registrar, name='registrar'),
    path('historico/', views.historico, name='historico'),
]
