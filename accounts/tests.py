from django.conf import settings
from django.contrib.staticfiles import finders
from django.http import HttpResponse
from django.test import TestCase, override_settings
from django.urls import include, path

from .models import Usuario
from .permissions import perfil_required


# ---------------------------------------------------------------------------
# Views e URLs usadas SÓ nos testes, para exercitar o decorator perfil_required.
# Elas não fazem parte do sistema.
# ---------------------------------------------------------------------------
@perfil_required(Usuario.Perfil.TREINADOR)
def so_treinador(request):
    return HttpResponse('ok')


@perfil_required(Usuario.Perfil.TREINADOR, Usuario.Perfil.ADMIN)
def treinador_ou_admin(request):
    return HttpResponse('ok')


# URLconf de teste: as rotas acima + as rotas reais do accounts
# (os templates 403/404 usam {% url 'accounts:home' %}, então precisam delas).
urlpatterns = [
    path('teste/treinador/', so_treinador),
    path('teste/treinador-ou-admin/', treinador_ou_admin),
    path('', include('accounts.urls')),
]


def criar_usuario(email, perfil, **extra):
    return Usuario.objects.create_user(
        email=email, password='senha-de-teste-123', perfil=perfil, **extra
    )


class PaginasBaseTests(TestCase):
    """Página inicial, arquivos estáticos e página 404 do projeto."""

    def test_home_abre_sem_login(self):
        resposta = self.client.get('/')
        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, 'home.html')
        self.assertTemplateUsed(resposta, 'base.html')
        self.assertContains(resposta, 'Gestão de Academia')

    def test_css_global_e_encontrado(self):
        # Garante que STATICFILES_DIRS aponta para a pasta static/ do projeto.
        self.assertIsNotNone(finders.find('css/style.css'))

    def test_pagina_inexistente_usa_o_404_do_projeto(self):
        resposta = self.client.get('/esta-pagina-nao-existe/')
        self.assertEqual(resposta.status_code, 404)
        self.assertTemplateUsed(resposta, '404.html')


@override_settings(ROOT_URLCONF='accounts.tests')
class PerfilRequiredTests(TestCase):
    """O decorator controla o acesso no servidor (RNF02)."""

    @classmethod
    def setUpTestData(cls):
        cls.aluno = criar_usuario('aluno@teste.com', Usuario.Perfil.ALUNO)
        cls.treinador = criar_usuario('treinador@teste.com', Usuario.Perfil.TREINADOR)
        cls.admin = criar_usuario('admin@teste.com', Usuario.Perfil.ADMIN)

    def test_anonimo_vai_para_o_login(self):
        resposta = self.client.get('/teste/treinador/')
        self.assertRedirects(
            resposta,
            f'{settings.LOGIN_URL}?next=/teste/treinador/',
            fetch_redirect_response=False,  # a tela de login só existe na Fase 1
        )

    def test_perfil_correto_acessa(self):
        self.client.force_login(self.treinador)
        resposta = self.client.get('/teste/treinador/')
        self.assertEqual(resposta.status_code, 200)

    def test_perfil_errado_recebe_403(self):
        self.client.force_login(self.aluno)
        resposta = self.client.get('/teste/treinador/')
        self.assertEqual(resposta.status_code, 403)
        self.assertTemplateUsed(resposta, '403.html')

    def test_admin_nao_herda_acesso_de_treinador(self):
        self.client.force_login(self.admin)
        resposta = self.client.get('/teste/treinador/')
        self.assertEqual(resposta.status_code, 403)

    def test_varios_perfis_permitidos(self):
        for usuario, esperado in [(self.treinador, 200), (self.admin, 200), (self.aluno, 403)]:
            with self.subTest(perfil=usuario.perfil):
                self.client.force_login(usuario)
                resposta = self.client.get('/teste/treinador-ou-admin/')
                self.assertEqual(resposta.status_code, esperado)

    def test_usuario_inativo_e_tratado_como_anonimo(self):
        inativo = criar_usuario('inativo@teste.com', Usuario.Perfil.TREINADOR, is_active=False)
        self.client.force_login(inativo)
        resposta = self.client.get('/teste/treinador/')
        self.assertEqual(resposta.status_code, 302)
