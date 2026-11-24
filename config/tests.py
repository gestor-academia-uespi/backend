"""Verificações da estrutura geral: painel admin e sincronia entre models e migrations."""

from django.contrib import admin
from django.core.management import call_command
from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.fabricas import SENHA
from accounts.models import Usuario


class PainelAdminTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.superusuario = Usuario.objects.create_superuser(email='root@teste.com', password=SENHA)

    def setUp(self):
        self.client.force_login(self.superusuario)

    def test_listas_busca_e_cadastro_de_todos_os_models_abrem(self):
        requisicao = RequestFactory().get('/')
        requisicao.user = self.superusuario
        for model, model_admin in admin.site._registry.items():
            opts = model._meta
            with self.subTest(model=opts.label):
                lista = reverse(f'admin:{opts.app_label}_{opts.model_name}_changelist')
                self.assertEqual(self.client.get(lista).status_code, 200)
                # "?q=" exercita o search_fields (erra se algum campo de busca for inválido)
                self.assertEqual(self.client.get(lista, {'q': 'teste'}).status_code, 200)
                adicionar = reverse(f'admin:{opts.app_label}_{opts.model_name}_add')
                esperado = 200 if model_admin.has_add_permission(requisicao) else 403
                self.assertEqual(self.client.get(adicionar).status_code, esperado)


class MigracoesTests(TestCase):

    def test_models_e_migrations_estao_sincronizados(self):
        # Falha se alguém alterar um model e esquecer de gerar a migration.
        try:
            call_command('makemigrations', check=True, dry_run=True, verbosity=0)
        except SystemExit:
            self.fail('Há mudanças nos models sem migration. Rode: python manage.py makemigrations')
