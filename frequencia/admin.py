from django.contrib import admin

from .models import Frequencia


@admin.register(Frequencia)
class FrequenciaAdmin(admin.ModelAdmin):
    list_display = ['aluno', 'data', 'data_hora', 'registrado_por']
    list_filter = ['data']
    search_fields = ['aluno__usuario__email']
    readonly_fields = ['data']
