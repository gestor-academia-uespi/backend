from django.contrib import admin

from .models import DiaTreino, Exercicio, FichaTreino, ItemTreino


@admin.register(Exercicio)
class ExercicioAdmin(admin.ModelAdmin):
    list_display = ['nome', 'grupo_muscular', 'ativo']
    list_filter = ['grupo_muscular', 'ativo']
    search_fields = ['nome', 'grupo_muscular']


class ItemTreinoInline(admin.TabularInline):
    model = ItemTreino
    extra = 1


class DiaTreinoInline(admin.TabularInline):
    model = DiaTreino
    extra = 1


@admin.register(FichaTreino)
class FichaTreinoAdmin(admin.ModelAdmin):
    list_display = ['aluno', 'treinador', 'data_inicio', 'data_validade', 'situacao']
    list_filter = ['situacao', 'treinador']
    search_fields = ['aluno__usuario__email']
    inlines = [DiaTreinoInline]


@admin.register(DiaTreino)
class DiaTreinoAdmin(admin.ModelAdmin):
    list_display = ['ficha', 'dia_semana', 'nome_treino']
    inlines = [ItemTreinoInline]
