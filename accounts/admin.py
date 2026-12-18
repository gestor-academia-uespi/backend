from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html_join
from django.utils.safestring import mark_safe

from .models import Aluno, HistoricoVinculo, Treinador, Usuario


@admin.register(Usuario)
class UsuarioAdmin(BaseUserAdmin):
    ordering = ['email']
    list_display = ['email', 'first_name', 'last_name', 'perfil', 'is_active', 'is_staff']
    list_filter = ['perfil', 'is_active', 'is_staff']
    search_fields = ['email', 'first_name', 'last_name']
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Dados pessoais', {'fields': ('first_name', 'last_name', 'perfil')}),
        ('Permissões', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Datas', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'perfil', 'password1', 'password2'),
        }),
    )


@admin.register(Treinador)
class TreinadorAdmin(admin.ModelAdmin):
    list_display = ['usuario', 'cref', 'especialidade', 'telefone']
    search_fields = ['usuario__email', 'cref']


@admin.register(Aluno)
class AlunoAdmin(admin.ModelAdmin):
    list_display = ['usuario', 'cpf', 'treinador', 'consentimento_lgpd']
    list_filter = ['treinador', 'consentimento_lgpd']
    search_fields = ['usuario__email', 'cpf']
    # O aceite só muda pelo painel, que grava data, hora e versão do termo (RNF03).
    # O histórico aparece aqui como texto somente leitura (os registros são imutáveis).
    readonly_fields = ['consentimento_lgpd', 'historico_de_consentimento']

    @admin.display(description='histórico de consentimento LGPD')
    def historico_de_consentimento(self, obj):
        if obj is None or obj.pk is None:
            return '—'
        registros = obj.consentimentos.all()
        if not registros:
            return 'Nenhum aceite registrado com data e versão.'
        return format_html_join(
            mark_safe('<br>'), '{}', ((str(r),) for r in registros))

    def save_model(self, request, obj, form, change):
        """Toda mudança de treinador feita aqui passa por Aluno.trocar_treinador(), para que
        o histórico (RN03) seja sempre gravado."""
        if change and 'treinador' in form.changed_data:
            novo_treinador = obj.treinador
            obj.treinador_id = form.initial.get('treinador')  # volta ao treinador anterior
            super().save_model(request, obj, form, change)    # salva os demais campos
            obj.trocar_treinador(novo_treinador)              # troca e registra o histórico
        else:
            super().save_model(request, obj, form, change)
            if not change and obj.treinador_id:
                obj.trocar_treinador(obj.treinador)           # primeiro vínculo do aluno


@admin.register(HistoricoVinculo)
class HistoricoVinculoAdmin(admin.ModelAdmin):
    """Somente consulta: o histórico é um registro e só é gravado por Aluno.trocar_treinador()."""

    list_display = ['aluno', 'treinador', 'data_inicio', 'data_fim']
    list_filter = ['treinador']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
