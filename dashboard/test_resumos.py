"""Testes das abas Treinos, Financeiro e Configurações do painel do administrador."""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.fabricas import (
    SENHA, criar_admin, criar_aluno, criar_exercicio, criar_plano, criar_treinador, dar_matricula_vigente,
)
from accounts.models import Aluno, Usuario
from planos.models import Matricula
from treinos.models import FichaTreino

from . import resumos


def aluno_nomeado(nome, email, cpf, treinador=None):
    aluno = criar_aluno(email, cpf, treinador=treinador)
    Usuario.objects.filter(pk=aluno.usuario_id).update(first_name=nome)
    return aluno


class AbaTreinosTests(TestCase):

    def setUp(self):
        hoje = timezone.localdate()
        self.treinador = criar_treinador()
        ana = aluno_nomeado('Ana', 'ana@x.com', '529.982.247-25', self.treinador)
        bruno = aluno_nomeado('Bruno', 'bruno@x.com', '123.456.789-09', self.treinador)
        carla = aluno_nomeado('Carla', 'carla@x.com', '111.444.777-35')
        aluno_nomeado('Diego', 'diego@x.com', '390.533.447-05', self.treinador)  # sem nenhuma ficha
        for aluno, dias in ((ana, 30), (bruno, 3), (carla, -2)):
            FichaTreino.objects.create(
                aluno=aluno, treinador=self.treinador, data_validade=hoje + timedelta(days=dias))
        FichaTreino.objects.create(  # ficha antiga da Ana
            aluno=ana, treinador=self.treinador, situacao=FichaTreino.Situacao.HISTORICO,
            data_validade=hoje - timedelta(days=40))
        self.client.force_login(criar_admin())

    def nomes(self, **filtros):
        return sorted(f.aluno.usuario.first_name for f in resumos.resumo_treinos(**filtros)['fichas'])

    def test_indicadores_contam_so_fichas_ativas(self):
        indicadores = resumos.resumo_treinos()['indicadores']
        self.assertEqual(indicadores, {'ativas': 3, 'a_vencer': 1, 'vencidas': 1, 'sem_ficha': 1})

    def test_filtro_de_situacao_da_ficha(self):
        self.assertEqual(self.nomes(), ['Ana', 'Ana', 'Bruno', 'Carla'])             # padrão: todas as fichas criadas
        self.assertEqual(self.nomes(situacao='ativas'), ['Ana', 'Bruno', 'Carla'])
        self.assertEqual(self.nomes(situacao='historico'), ['Ana'])
        self.assertEqual(self.nomes(situacao='valor-invalido'), ['Ana', 'Ana', 'Bruno', 'Carla'])

    def test_filtro_de_validade_e_de_nome(self):
        self.assertEqual(self.nomes(validade='vencidas'), ['Carla'])
        self.assertEqual(self.nomes(validade='a_vencer'), ['Bruno'])
        self.assertEqual(self.nomes(termo='bru'), ['Bruno'])
        self.assertEqual(self.nomes(termo='zzz'), [])

    def test_tela_abre_e_mostra_as_fichas(self):
        resposta = self.client.get(reverse('dashboard:treinos'), {'validade': 'vencidas'})
        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, 'dashboard/treinos.html')
        self.assertContains(resposta, 'Carla')
        self.assertNotContains(resposta, 'Bruno')
        self.assertContains(resposta, 'Ficha vencida')

    def test_aba_fichas_mostra_todas_e_a_ficha_em_uso_de_cada_aluno(self):
        ana_ativa = FichaTreino.objects.get(aluno__usuario__first_name='Ana', situacao='ATIVA')
        ana_antiga = FichaTreino.objects.get(aluno__usuario__first_name='Ana', situacao='HISTORICO')
        resposta = self.client.get(reverse('dashboard:treinos'))
        self.assertContains(resposta, 'aria-label="Abas de Treinos"')
        self.assertContains(resposta, '>Fichas</a>')
        fichas = {f.pk: f for f in resposta.context['fichas']}
        self.assertEqual(len(fichas), 4)  # a ativa e a antiga da Ana aparecem
        # As duas linhas da Ana apontam para a MESMA ficha em uso: a ativa.
        self.assertEqual(fichas[ana_ativa.pk].em_uso, ana_ativa)
        self.assertEqual(fichas[ana_antiga.pk].em_uso, ana_ativa)
        self.assertContains(resposta, f'Ficha nº {ana_ativa.pk}')
        self.assertContains(resposta, 'Em uso')

    def test_aluno_sem_ficha_ativa_aparece_como_nenhuma_em_uso(self):
        FichaTreino.objects.filter(aluno__usuario__first_name='Carla').update(situacao='HISTORICO')
        resposta = self.client.get(reverse('dashboard:treinos'), {'q': 'carla'})
        self.assertContains(resposta, 'Nenhuma em uso')

    def test_detalhe_do_aluno_mostra_a_ficha_em_uso(self):
        ana = Aluno.objects.get(usuario__first_name='Ana')
        ativa = FichaTreino.objects.get(aluno=ana, situacao='ATIVA')
        resposta = self.client.get(reverse('dashboard:aluno_detalhe', args=[ana.pk]))
        self.assertContains(resposta, f'Ficha nº {ativa.pk}')
        self.assertContains(resposta, str(self.treinador))
        diego = Aluno.objects.get(usuario__first_name='Diego')
        resposta = self.client.get(reverse('dashboard:aluno_detalhe', args=[diego.pk]))
        self.assertContains(resposta, 'Nenhuma ficha em uso')

    def test_tela_sem_resultado_mostra_aviso(self):
        resposta = self.client.get(reverse('dashboard:treinos'), {'q': 'zzz'})
        self.assertContains(resposta, 'Nenhuma ficha encontrada')


class AbaFinanceiroTests(TestCase):

    def setUp(self):
        hoje = timezone.localdate()
        self.mensal = criar_plano('Mensal', 1, '100.00')
        self.trimestral = criar_plano('Trimestral', 3, '270.00')
        criar_plano('Antigo', 1, '50.00', ativo=False)
        a = criar_aluno('a@x.com', '529.982.247-25'); dar_matricula_vigente(a, self.mensal, 20)        # vigente
        b = criar_aluno('b@x.com', '123.456.789-09'); dar_matricula_vigente(b, self.trimestral, 5)    # vigente, a vencer
        c = criar_aluno('c@x.com', '111.444.777-35'); dar_matricula_vigente(c, self.mensal, -3)       # vencida
        d = criar_aluno('d@x.com', '390.533.447-05')                                                  # cancelada, iniciada hoje
        Matricula.objects.create(aluno=d, plano=self.mensal, data_inicio=hoje, data_vencimento=hoje + timedelta(days=30),
                                 situacao=Matricula.Situacao.CANCELADA)
        e = criar_aluno('e@x.com', '987.654.321-00')                                                  # vigente, iniciada hoje
        Matricula.objects.create(aluno=e, plano=self.mensal, data_inicio=hoje, data_vencimento=hoje + timedelta(days=30))
        self.client.force_login(criar_admin())

    def test_valores_calculados_a_partir_dos_planos(self):
        dados = resumos.resumo_financeiro()
        self.assertEqual(dados['total_vigentes'], 3)                       # a, b e e
        self.assertEqual(dados['valor_vigentes'], Decimal('470.00'))       # 100 + 270 + 100
        self.assertEqual((dados['total_mes'], dados['valor_mes']), (1, Decimal('100.00')))  # só a "e"; a cancelada não conta
        self.assertEqual((dados['total_a_vencer'], dados['valor_a_vencer']), (1, Decimal('270.00')))
        self.assertEqual((dados['total_vencidas'], dados['valor_vencidas']), (1, Decimal('100.00')))

    def test_quadro_por_plano(self):
        linhas = {l['plano'].nome: (l['matriculas'], l['valor']) for l in resumos.resumo_financeiro()['por_plano']}
        self.assertEqual(linhas, {'Mensal': (2, Decimal('200.00')), 'Trimestral': (1, Decimal('270.00'))})  # plano inativo sem matrícula não aparece

    def test_tela_abre_e_deixa_claro_que_nao_sao_pagamentos(self):
        resposta = self.client.get(reverse('dashboard:financeiro'))
        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, 'dashboard/financeiro.html')
        self.assertContains(resposta, '470,00')
        self.assertContains(resposta, 'não representam dinheiro recebido')

    def test_tela_abre_sem_nenhum_dado(self):
        Matricula.objects.all().delete()
        resposta = self.client.get(reverse('dashboard:financeiro'))
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.context['total_vigentes'], 0)
        self.assertEqual(resposta.context['valor_vigentes'], Decimal('0'))


class AbaConfiguracoesTests(TestCase):

    def setUp(self):
        self.plano = criar_plano('Mensal', 1, '99.90')
        criar_plano('Antigo', 1, '50.00', ativo=False)
        criar_exercicio('Supino reto', 'Peito')
        criar_exercicio('Crucifixo', 'Peito', ativo=False)
        criar_exercicio('Agachamento', 'Pernas')
        dar_matricula_vigente(criar_aluno(), self.plano)

    def test_resumo(self):
        dados = resumos.resumo_configuracoes()
        self.assertEqual((dados['exercicios_ativos'], dados['exercicios_inativos']), (2, 1))
        self.assertEqual({g.nome: g.total_exercicios for g in dados['grupos']}, {'Peito': 2, 'Pernas': 1})
        self.assertEqual({p.nome: p.total_matriculas for p in dados['planos']}, {'Mensal': 1, 'Antigo': 0})
        self.assertEqual(dados['validade_padrao_ficha'], 45)

    def test_administrador_com_acesso_ao_django_admin_ve_os_atalhos(self):
        self.client.force_login(criar_admin())
        resposta = self.client.get(reverse('dashboard:configuracoes'))
        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, 'dashboard/configuracoes.html')
        self.assertContains(resposta, 'Mensal')
        self.assertContains(resposta, reverse('admin:planos_plano_changelist'))

    def test_administrador_sem_acesso_ao_django_admin_nao_ve_os_atalhos(self):
        usuario = Usuario.objects.create_user(email='sem-staff@x.com', password=SENHA, perfil=Usuario.Perfil.ADMIN)
        self.client.force_login(usuario)
        resposta = self.client.get(reverse('dashboard:configuracoes'))
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, reverse('admin:planos_plano_changelist'))
        self.assertContains(resposta, 'não tem acesso ao Django Admin')
