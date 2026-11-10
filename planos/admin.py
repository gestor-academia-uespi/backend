from django.contrib import admin

from .models import Matricula, Plano


@admin.register(Plano)
class PlanoAdmin(admin.ModelAdmin):
    list_display = ['nome', 'duracao_meses', 'valor', 'ativo']
    list_filter = ['ativo']


@admin.register(Matricula)
class MatriculaAdmin(admin.ModelAdmin):
    list_display = ['aluno', 'plano', 'data_inicio', 'data_vencimento', 'situacao']
    list_filter = ['situacao', 'plano']
    search_fields = ['aluno__usuario__email']
