from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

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


@admin.register(HistoricoVinculo)
class HistoricoVinculoAdmin(admin.ModelAdmin):
    list_display = ['aluno', 'treinador', 'data_inicio', 'data_fim']
    list_filter = ['treinador']
