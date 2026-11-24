from datetime import date, timedelta
from io import StringIO

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.contrib.staticfiles import finders
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.test import TestCase, override_settings
from django.urls import include, path, reverse
from django.utils import timezone

from frequencia.models import Frequencia
from planos.models import Matricula, Plano
from treinos.models import DiaTreino, Exercicio, FichaTreino, GrupoMuscular, ItemTreino

from .fabricas import SENHA, criar_aluno, criar_treinador
from .models import Aluno, HistoricoVinculo, Treinador, Usuario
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


class TrocarTreinadorTests(TestCase):
    """Aluno.trocar_treinador(): vínculo com histórico (RN03) e a constraint do banco (D11)."""

    def setUp(self):
        self.t1 = criar_treinador('t1@teste.com', '000001-G/PI')
        self.t2 = criar_treinador('t2@teste.com', '000002-G/PI')
        self.aluno = criar_aluno()
        self.hoje = timezone.localdate()

    def abertos(self):
        return HistoricoVinculo.objects.filter(aluno=self.aluno, data_fim__isnull=True)

    def test_primeiro_vinculo(self):
        self.aluno.trocar_treinador(self.t1)
        self.aluno.refresh_from_db()
        self.assertEqual(self.aluno.treinador, self.t1)
        self.assertEqual(self.abertos().get().treinador, self.t1)

    def test_troca_fecha_o_vinculo_anterior_e_abre_um_novo(self):
        self.aluno.trocar_treinador(self.t1, data=self.hoje - timedelta(days=30))
        self.aluno.trocar_treinador(self.t2, data=self.hoje)
        antigo = HistoricoVinculo.objects.get(aluno=self.aluno, treinador=self.t1)
        self.assertEqual(antigo.data_fim, self.hoje)
        self.assertEqual(self.abertos().get().treinador, self.t2)
        self.assertEqual(HistoricoVinculo.objects.filter(aluno=self.aluno).count(), 2)
        self.aluno.refresh_from_db()
        self.assertEqual(self.aluno.treinador, self.t2)

    def test_troca_nao_altera_a_autoria_da_ficha(self):
        self.aluno.trocar_treinador(self.t1)
        ficha = FichaTreino.objects.create(aluno=self.aluno, treinador=self.t1)
        self.aluno.trocar_treinador(self.t2)
        ficha.refresh_from_db()
        self.assertEqual(ficha.treinador, self.t1)  # continua sendo quem criou (D8)

    def test_mesmo_treinador_nao_cria_registro(self):
        self.aluno.trocar_treinador(self.t1)
        self.aluno.trocar_treinador(self.t1)
        self.assertEqual(HistoricoVinculo.objects.filter(aluno=self.aluno).count(), 1)

    def test_remover_treinador_fecha_o_vinculo(self):
        self.aluno.trocar_treinador(self.t1)
        self.aluno.trocar_treinador(None)
        self.aluno.refresh_from_db()
        self.assertIsNone(self.aluno.treinador)
        self.assertEqual(self.abertos().count(), 0)

    def test_data_anterior_ao_inicio_do_vinculo_e_recusada(self):
        self.aluno.trocar_treinador(self.t1, data=self.hoje)
        with self.assertRaises(ValueError):
            self.aluno.trocar_treinador(self.t2, data=self.hoje - timedelta(days=1))
        self.assertEqual(self.abertos().get().treinador, self.t1)  # nada mudou

    def test_aluno_com_treinador_sem_historico_passa_a_ter_vinculo(self):
        # Situação herdada: treinador definido direto, sem registro no histórico.
        Aluno.objects.filter(pk=self.aluno.pk).update(treinador=self.t1)
        self.aluno.refresh_from_db()
        self.aluno.trocar_treinador(self.t1)
        self.assertEqual(self.abertos().get().treinador, self.t1)

    def test_banco_impede_dois_vinculos_abertos(self):
        HistoricoVinculo.objects.create(aluno=self.aluno, treinador=self.t1, data_inicio=self.hoje)
        with self.assertRaises(IntegrityError), transaction.atomic():
            HistoricoVinculo.objects.create(aluno=self.aluno, treinador=self.t2, data_inicio=self.hoje)

    def test_varios_vinculos_encerrados_sao_permitidos(self):
        for treinador in (self.t1, self.t2):
            HistoricoVinculo.objects.create(
                aluno=self.aluno, treinador=treinador,
                data_inicio=self.hoje - timedelta(days=10), data_fim=self.hoje - timedelta(days=5))
        HistoricoVinculo.objects.create(aluno=self.aluno, treinador=self.t1, data_inicio=self.hoje)
        self.assertEqual(HistoricoVinculo.objects.filter(aluno=self.aluno).count(), 3)


class AlunoAdminTests(TestCase):
    """O painel admin grava o histórico de vínculo sempre que o treinador muda."""

    def setUp(self):
        admin = Usuario.objects.create_superuser(email='root@teste.com', password=SENHA)
        self.client.force_login(admin)
        self.t1 = criar_treinador('t1@teste.com', '000001-G/PI')
        self.t2 = criar_treinador('t2@teste.com', '000002-G/PI')

    def dados(self, aluno_ou_usuario, treinador, cpf, telefone=''):
        usuario = getattr(aluno_ou_usuario, 'usuario', aluno_ou_usuario)
        return {
            'usuario': usuario.pk,
            'treinador': treinador.pk,
            'cpf': cpf,
            'data_nascimento': '2000-01-01',
            'telefone': telefone,
            'consentimento_lgpd': 'on',
        }

    def test_cadastro_pelo_admin_registra_o_primeiro_vinculo(self):
        usuario = Usuario.objects.create_user(
            email='novo@teste.com', password=SENHA, perfil=Usuario.Perfil.ALUNO)
        resposta = self.client.post(
            reverse('admin:accounts_aluno_add'), self.dados(usuario, self.t1, '222.222.222-22'))
        self.assertEqual(resposta.status_code, 302)  # salvou e redirecionou
        aluno = Aluno.objects.get(usuario=usuario)
        self.assertEqual(aluno.vinculos.get(data_fim__isnull=True).treinador, self.t1)

    def test_troca_de_treinador_pelo_admin_gera_historico(self):
        aluno = criar_aluno()
        aluno.trocar_treinador(self.t1)
        resposta = self.client.post(
            reverse('admin:accounts_aluno_change', args=[aluno.pk]),
            self.dados(aluno, self.t2, aluno.cpf))
        self.assertEqual(resposta.status_code, 302)
        aluno.refresh_from_db()
        self.assertEqual(aluno.treinador, self.t2)
        self.assertEqual(aluno.vinculos.count(), 2)
        self.assertEqual(aluno.vinculos.get(data_fim__isnull=True).treinador, self.t2)

    def test_editar_outro_campo_nao_mexe_no_historico(self):
        aluno = criar_aluno()
        aluno.trocar_treinador(self.t1)
        resposta = self.client.post(
            reverse('admin:accounts_aluno_change', args=[aluno.pk]),
            self.dados(aluno, self.t1, aluno.cpf, telefone='86 99999-0000'))
        self.assertEqual(resposta.status_code, 302)
        aluno.refresh_from_db()
        self.assertEqual(aluno.telefone, '86 99999-0000')
        self.assertEqual(aluno.vinculos.count(), 1)

    def test_historico_de_vinculo_e_somente_consulta(self):
        self.assertEqual(self.client.get(reverse('admin:accounts_historicovinculo_add')).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin:accounts_historicovinculo_changelist')).status_code, 200)


class CriarDadosDemoTests(TestCase):
    """Comando criar_dados_demo: só em DEBUG, sem duplicar e com os cenários esperados."""

    MODELS = [Usuario, Treinador, Aluno, HistoricoVinculo, GrupoMuscular, Exercicio, Plano,
              Matricula, FichaTreino, DiaTreino, ItemTreino, Frequencia]

    def executar(self, *opcoes):
        call_command('criar_dados_demo', *opcoes, stdout=StringIO())

    def contagens(self):
        return {model.__name__: model.objects.count() for model in self.MODELS}

    def aluno(self, prefixo):
        return Aluno.objects.get(usuario__email=f'{prefixo}@demo.academia.local')

    def test_recusa_rodar_fora_do_modo_debug(self):
        # Nos testes o DEBUG é False por padrão.
        with self.assertRaises(CommandError):
            self.executar()
        self.assertEqual(Usuario.objects.count(), 0)

    @override_settings(DEBUG=True)
    def test_pode_rodar_varias_vezes_sem_duplicar(self):
        self.executar()
        antes = self.contagens()
        self.assertGreater(antes['Aluno'], 0)
        self.executar()
        self.executar()
        self.assertEqual(self.contagens(), antes)

    @override_settings(DEBUG=True)
    def test_cenarios_de_demonstracao(self):
        self.executar()
        # Acesso por matrícula
        self.assertTrue(self.aluno('ana').tem_matricula_vigente())
        self.assertTrue(self.aluno('bruno').tem_matricula_vigente())
        self.assertFalse(self.aluno('carla').tem_matricula_vigente())  # vencida
        self.assertFalse(self.aluno('elisa').tem_matricula_vigente())  # trancada
        self.assertFalse(self.aluno('fabio').tem_matricula_vigente())  # sem matrícula
        # Validade das fichas
        ficha_bruno = FichaTreino.objects.get(aluno=self.aluno('bruno'), situacao='ATIVA')
        self.assertEqual(ficha_bruno.dias_para_vencer(), 5)
        ficha_diego = FichaTreino.objects.get(aluno=self.aluno('diego'), situacao='ATIVA')
        self.assertTrue(ficha_diego.esta_vencida())
        # Histórico de vínculo: a Carla passou de um treinador para outro
        carla = self.aluno('carla')
        self.assertEqual(carla.vinculos.count(), 2)
        self.assertEqual(carla.vinculos.get(data_fim__isnull=True).treinador, carla.treinador)
        self.assertIsNone(self.aluno('fabio').treinador)
        # Estrutura da ficha da Ana: 3 dias, 3 exercícios por dia, 2 grupos por dia
        ana = self.aluno('ana')
        dias = DiaTreino.objects.filter(ficha__aluno=ana)
        self.assertEqual(dias.count(), 3)
        self.assertEqual(ItemTreino.objects.filter(dia__in=dias).count(), 9)
        for dia in dias:
            self.assertEqual(dia.grupos_musculares.count(), 2)
        # Um administrador consegue entrar no painel
        admin = Usuario.objects.get(email='admin@demo.academia.local')
        self.assertTrue(admin.is_staff and admin.is_superuser)
        self.assertTrue(admin.check_password('demo12345'))

    @override_settings(DEBUG=True)
    def test_nao_sobrescreve_alteracoes_feitas_depois_da_criacao(self):
        self.executar()
        ana = self.aluno('ana')
        matricula = Matricula.objects.get(aluno=ana)
        ficha = FichaTreino.objects.get(aluno=ana, situacao='ATIVA')
        dia = DiaTreino.objects.filter(ficha=ficha).first()
        item = ItemTreino.objects.filter(dia=dia).first()

        # Alterações como as que as telas ou o admin fariam:
        Matricula.objects.filter(pk=matricula.pk).update(situacao=Matricula.Situacao.CANCELADA)
        FichaTreino.objects.filter(pk=ficha.pk).update(data_validade=date(2030, 1, 1))
        dia.grupos_musculares.set([])
        ItemTreino.objects.filter(pk=item.pk).update(series=9)
        Usuario.objects.filter(pk=ana.usuario_id).update(first_name='Alterado')

        self.executar()  # rodar de novo NÃO deve desfazer nada
        matricula.refresh_from_db()
        ficha.refresh_from_db()
        item.refresh_from_db()
        ana.usuario.refresh_from_db()
        self.assertEqual(matricula.situacao, Matricula.Situacao.CANCELADA)
        self.assertEqual(ficha.data_validade, date(2030, 1, 1))
        self.assertEqual(dia.grupos_musculares.count(), 0)
        self.assertEqual(item.series, 9)
        self.assertEqual(ana.usuario.first_name, 'Alterado')

        self.executar('--redefinir-cenarios')  # só com a opção, os cenários são reaplicados
        matricula.refresh_from_db()
        ficha.refresh_from_db()
        item.refresh_from_db()
        ana.usuario.refresh_from_db()
        self.assertEqual(matricula.situacao, Matricula.Situacao.ATIVA)
        self.assertEqual(ficha.data_validade, timezone.localdate() + timedelta(days=30))
        self.assertEqual(dia.grupos_musculares.count(), 2)
        self.assertEqual(item.series, 9)                    # itens e dados pessoais nunca são tocados
        self.assertEqual(ana.usuario.first_name, 'Alterado')
