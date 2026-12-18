from django.contrib import admin

from .models import RegistroAuditoria


@admin.register(RegistroAuditoria)
class RegistroAuditoriaAdmin(admin.ModelAdmin):
    """Consulta somente leitura: ninguém cria, edita ou apaga registros de auditoria pelo Django Admin."""

    list_display = ['criado_em', 'usuario_email', 'operacao', 'modelo', 'objeto_id', 'objeto_repr']
    list_filter = ['operacao', 'modelo']
    search_fields = ['usuario_email', 'objeto_repr', 'objeto_id']
    date_hierarchy = 'criado_em'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
