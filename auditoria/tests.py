"""RNF04: trilha de auditoria de matrículas, fichas de treino e frequência."""

from datetime import timedelta

from django.db import transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.fabricas import (
    criar_admin, criar_aluno, criar_exercicio, criar_plano, criar_treinador, dar_matricula_vigente,
)
from config.imutavel import RegistroImutavelError
from frequencia.models import Frequencia
from frequencia.servicos import registrar_presencas
from planos.models import Matricula
from planos import servicos as matriculas
from treinos.models import DiaTreino, FichaTreino, GrupoMuscular, ItemTreino
from treinos.servicos import renovar_ficha
from treinos.test_fichas import post_ficha

from .models import Operacao, RegistroAuditoria


def logs(modelo=None, **filtro):
    consulta = RegistroAuditoria.objects.filter(**filtro)
    return consulta.filter(modelo=modelo) if modelo else consulta


class MatriculaAuditadaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = criar_admin()
        cls.plano = criar_plano()
        cls.aluno = criar_aluno()

    def setUp(self):
        self.client.force_login(self.admin)

    def test_criacao_pela_tela_identifica_usuario_e_valores(self):
        hoje = timezone.localdate()
        self.client.post(reverse('dashboard:matricula_nova'), {
            'aluno': self.aluno.pk, 'plano': self.plano.pk, 'data_inicio': hoje.isoformat(), 'data_vencimento': ''})
        m = Matricula.objects.get()
        r = logs('planos.matricula').get()
        self.assertEqual(r.operacao, Operacao.CRIACAO)
        self.assertEqual(r.usuario, self.admin)
        self.assertEqual(r.usuario_email, self.admin.email)
        self.assertEqual(r.objeto_id, str(m.pk))
        self.assertIsNone(r.dados_antes)
        self.assertEqual(r.dados_depois['situacao'], 'ATIVA')
        self.assertEqual(r.dados_depois['plano_id'], self.plano.pk)
        self.assertEqual(r.dados_depois['data_inicio'], hoje.isoformat())
        self.assertEqual(r.origem, 'POST /painel/matriculas/nova/')
        self.assertTrue(timezone.is_aware(r.criado_em))

    def test_alteracao_guarda_so_o_que_mudou_com_antes_e_depois(self):
        m = dar_matricula_vigente(self.aluno, self.plano)
        self.client.post(reverse('dashboard:matricula_trancar', args=[m.pk]))
        r = logs('planos.matricula', operacao=Operacao.ALTERACAO).get()
        self.assertEqual(r.dados_antes, {'situacao': 'ATIVA'})
        self.assertEqual(r.dados_depois, {'situacao': 'TRANCADA'})
        self.assertEqual(r.usuario, self.admin)
        self.assertIn('/trancar/', r.origem)

    def test_cancelar_e_renovar(self):
        m = dar_matricula_vigente(self.aluno, self.plano, dias_restantes=-3)
        self.client.post(reverse('dashboard:matricula_renovar', args=[m.pk]), {'plano': self.plano.pk})
        self.assertEqual(logs('planos.matricula', operacao=Operacao.CRIACAO).count(), 2)  # a do setup + a renovada
        ultima = logs('planos.matricula', operacao=Operacao.CRIACAO, usuario=self.admin).get()
        self.assertEqual(ultima.dados_depois['situacao'], 'ATIVA')

    def test_mesmo_valor_em_formatos_diferentes_nao_vira_alteracao_falsa(self):
        from decimal import Decimal
        t = criar_treinador(); aluno = criar_aluno('d@x.com', '529.982.247-25', t)
        ficha = FichaTreino.objects.create(aluno=aluno, treinador=t, data_validade=timezone.localdate() + timedelta(days=9))
        dia = DiaTreino.objects.create(ficha=ficha, dia_semana=0, nome_treino='A')
        item = ItemTreino.objects.create(dia=dia, exercicio=criar_exercicio(), ordem=1, series=3, repeticoes='10', carga_kg=Decimal('20'))
        antes = logs().count()
        item.carga_kg = Decimal('20.00')  # mesmo valor, outro formato
        item.save()
        self.assertEqual(logs().count(), antes)

    def test_salvar_sem_mudar_nada_nao_gera_registro(self):
        m = dar_matricula_vigente(self.aluno, self.plano)
        antes = logs().count()
        m.save()
        m.save(update_fields=['situacao'])
        self.assertEqual(logs().count(), antes)

    def test_update_fields_so_considera_os_campos_gravados(self):
        m = dar_matricula_vigente(self.aluno, self.plano)
        m.situacao = 'TRANCADA'
        m.data_vencimento = m.data_vencimento + timedelta(days=99)  # mudou na memória, mas NÃO será gravado
        m.save(update_fields=['situacao'])
        r = logs('planos.matricula', operacao=Operacao.ALTERACAO).get()
        self.assertEqual(set(r.dados_depois), {'situacao'})

    def test_exclusao_guarda_o_que_foi_apagado(self):
        m = dar_matricula_vigente(self.aluno, self.plano)
        pk = m.pk
        m.delete()
        r = logs('planos.matricula', operacao=Operacao.EXCLUSAO).get()
        self.assertEqual(r.objeto_id, str(pk))
        self.assertEqual(r.dados_antes['situacao'], 'ATIVA')
        self.assertIsNone(r.dados_depois)

    def test_fora_de_requisicao_o_responsavel_e_o_sistema(self):
        dar_matricula_vigente(self.aluno, self.plano)
        r = logs('planos.matricula').get()
        self.assertIsNone(r.usuario)
        self.assertEqual(r.origem, 'sistema')
        self.assertEqual(r.usuario_email, '')


class TransacaoTests(TestCase):
    def test_operacao_desfeita_nao_deixa_registro(self):
        aluno = criar_aluno()
        plano = criar_plano()

        class Falha(Exception):
            pass

        with self.assertRaises(Falha):
            with transaction.atomic():
                dar_matricula_vigente(aluno, plano)
                self.assertEqual(logs('planos.matricula').count(), 1)  # dentro da transação já existe
                raise Falha()
        self.assertEqual(Matricula.objects.count(), 0)
        self.assertEqual(logs('planos.matricula').count(), 0)  # rollback levou o registro junto

    def test_cadastro_de_aluno_que_falha_nao_audita_a_matricula(self):
        admin = criar_admin()
        self.client.force_login(admin)
        inativo = criar_plano('Velho', ativo=False)
        self.client.post(reverse('dashboard:aluno_novo'), {
            'nome': 'Maria Souza', 'email': 'm@x.com', 'senha': 'SenhaForte#2026', 'senha_confirmacao': 'SenhaForte#2026',
            'cpf': '529.982.247-25', 'data_nascimento': '1995-05-10', 'consentimento_lgpd': 'on',
            'plano': inativo.pk, 'data_inicio': '2026-12-01'})
        self.assertEqual(logs().count(), 0)

    def test_falha_na_renovacao_da_ficha_nao_deixa_nada_auditado(self):
        from unittest import mock
        t = criar_treinador()
        aluno = criar_aluno(treinador=t)
        ficha = FichaTreino.objects.create(aluno=aluno, treinador=t, data_validade=timezone.localdate() + timedelta(days=9))
        dia = DiaTreino.objects.create(ficha=ficha, dia_semana=0, nome_treino='A')
        ItemTreino.objects.create(dia=dia, exercicio=criar_exercicio(), ordem=1, series=3, repeticoes='10')
        antes = logs().count()
        with mock.patch('treinos.servicos.registrar_criacoes', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                renovar_ficha(ficha, t, timezone.localdate() + timedelta(days=45))
        self.assertEqual(logs().count(), antes)
        ficha.refresh_from_db()
        self.assertEqual(ficha.situacao, 'ATIVA')


class FichaAuditadaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = criar_treinador()
        cls.aluno = criar_aluno(treinador=cls.t)
        cls.supino = criar_exercicio('Supino reto', 'Peito')
        cls.agacho = criar_exercicio('Agachamento', 'Pernas')
        cls.hoje = timezone.localdate()

    def setUp(self):
        self.client.force_login(self.t.usuario)

    def criar_ficha_pela_tela(self):
        self.client.post(reverse('treinos:nova', args=[self.aluno.pk]),
                         post_ficha(self.hoje + timedelta(days=45), {0: ('Treino A', [(self.supino.pk, 4, '10')])}))
        return FichaTreino.objects.get(aluno=self.aluno, situacao='ATIVA')

    def test_criar_ficha_audita_ficha_dia_e_exercicio_com_o_treinador(self):
        ficha = self.criar_ficha_pela_tela()
        for modelo in ('treinos.fichatreino', 'treinos.diatreino', 'treinos.itemtreino'):
            r = logs(modelo, operacao=Operacao.CRIACAO).get()
            self.assertEqual(r.usuario, self.t.usuario, modelo)
        self.assertEqual(logs('treinos.fichatreino').get().objeto_id, str(ficha.pk))
        item = logs('treinos.itemtreino').get()
        self.assertEqual(item.dados_depois['series'], 4)
        self.assertEqual(item.dados_depois['repeticoes'], '10')

    def test_editar_carga_audita_valor_anterior_e_posterior(self):
        ficha = self.criar_ficha_pela_tela()
        dia = ficha.dias.get(); item = dia.itens.get()
        d = post_ficha(self.hoje + timedelta(days=45), {0: ('Treino A', [(self.supino.pk, 4, '10')])})
        d.update({'itens0-TOTAL_FORMS': '1', 'itens0-INITIAL_FORMS': '1', 'itens0-0-id': str(item.pk),
                  'itens0-0-dia': str(dia.pk), 'itens0-0-carga_kg': '55'})
        self.client.post(reverse('treinos:editar', args=[ficha.pk]), d)
        r = logs('treinos.itemtreino', operacao=Operacao.ALTERACAO).get()
        self.assertEqual(r.dados_antes, {'carga_kg': '20.00'})
        self.assertEqual(r.dados_depois, {'carga_kg': '55.00'})
        self.assertEqual(r.usuario, self.t.usuario)
        self.assertEqual(r.objeto_id, str(item.pk))

    def test_nova_ficha_registra_a_anterior_indo_para_o_historico(self):
        antiga = self.criar_ficha_pela_tela()
        self.client.post(reverse('treinos:nova', args=[self.aluno.pk]),
                         post_ficha(self.hoje + timedelta(days=45), {1: ('B', [(self.agacho.pk, 3, '12')])}))
        r = logs('treinos.fichatreino', operacao=Operacao.ALTERACAO).get()
        self.assertEqual(r.objeto_id, str(antiga.pk))
        self.assertEqual(r.dados_antes, {'situacao': 'ATIVA'})
        self.assertEqual(r.dados_depois, {'situacao': 'HISTORICO'})

    def test_remover_dia_audita_exclusoes_em_cascata(self):
        ficha = self.criar_ficha_pela_tela()
        self.client.post(reverse('treinos:editar', args=[ficha.pk]),
                         post_ficha(self.hoje + timedelta(days=45), {3: ('Novo', [(self.agacho.pk, 3, '10')])}))
        self.assertEqual(logs('treinos.diatreino', operacao=Operacao.EXCLUSAO).count(), 1)
        self.assertEqual(logs('treinos.itemtreino', operacao=Operacao.EXCLUSAO).count(), 1)
        exc = logs('treinos.itemtreino', operacao=Operacao.EXCLUSAO).get()
        self.assertEqual(exc.dados_antes['series'], 4)

    def test_renovacao_audita_a_copia_inclusive_os_exercicios_em_lote(self):
        ficha = self.criar_ficha_pela_tela()
        antes_itens = logs('treinos.itemtreino', operacao=Operacao.CRIACAO).count()
        nova, _ = renovar_ficha(ficha, self.t, self.hoje + timedelta(days=45))
        self.assertEqual(logs('treinos.itemtreino', operacao=Operacao.CRIACAO).count(), antes_itens + 1)
        novo_item = ItemTreino.objects.get(dia__ficha=nova)
        self.assertTrue(logs('treinos.itemtreino', objeto_id=str(novo_item.pk), operacao=Operacao.CRIACAO).exists())
        self.assertEqual(logs('treinos.fichatreino', operacao=Operacao.ALTERACAO).get().dados_depois, {'situacao': 'HISTORICO'})

    def test_grupos_musculares_do_dia_sao_auditados(self):
        ficha = self.criar_ficha_pela_tela()
        dia = ficha.dias.get()
        peito, _ = GrupoMuscular.objects.get_or_create(nome='Peito')
        triceps, _ = GrupoMuscular.objects.get_or_create(nome='Tríceps')
        dia.grupos_musculares.set([peito])
        dia.grupos_musculares.set([peito, triceps])
        r = logs('treinos.diatreino', operacao=Operacao.ALTERACAO).order_by('pk').last()
        self.assertEqual(r.dados_antes, {'grupos_musculares': ['Peito']})
        self.assertEqual(r.dados_depois, {'grupos_musculares': ['Peito', 'Tríceps']})


class FrequenciaAuditadaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = criar_treinador()
        cls.aluno = criar_aluno(treinador=cls.t)
        dar_matricula_vigente(cls.aluno, criar_plano())
        cls.hoje = timezone.localdate()

    def test_presenca_registrada_audita_com_responsavel(self):
        registrar_presencas([self.aluno], self.hoje, self.t.usuario)
        r = logs('frequencia.frequencia').get()
        self.assertEqual(r.operacao, Operacao.CRIACAO)
        self.assertEqual(r.usuario, self.t.usuario)  # fora de requisição, vem de registrado_por
        self.assertEqual(r.dados_depois['aluno_id'], self.aluno.pk)
        self.assertEqual(r.dados_depois['data'], self.hoje.isoformat())

    def test_pela_tela_do_treinador(self):
        self.client.force_login(self.t.usuario)
        self.client.post(reverse('frequencia:registrar'), {'data': self.hoje.isoformat(), 'alunos': [self.aluno.pk]})
        r = logs('frequencia.frequencia').get()
        self.assertEqual(r.usuario, self.t.usuario)
        self.assertEqual(r.origem, 'POST /treinador/frequencia/')

    def test_pela_tela_do_admin(self):
        admin = criar_admin()
        self.client.force_login(admin)
        agora = timezone.localtime()
        self.client.post(reverse('dashboard:frequencia'), {
            'aluno': self.aluno.pk, 'data': agora.date().isoformat(), 'hora': '00:01'})
        self.assertEqual(logs('frequencia.frequencia').get().usuario, admin)

    def test_duplicidade_nao_gera_registro(self):
        registrar_presencas([self.aluno], self.hoje, self.t.usuario)
        r = registrar_presencas([self.aluno], self.hoje, self.t.usuario)
        self.assertEqual(len(r.ja_presentes), 1)
        self.assertEqual(Frequencia.objects.count(), 1)
        self.assertEqual(logs('frequencia.frequencia').count(), 1)  # a tentativa duplicada não foi concluída

    def test_exclusao_de_frequencia_e_auditada(self):
        registrar_presencas([self.aluno], self.hoje, self.t.usuario)
        Frequencia.objects.get().delete()
        self.assertEqual(logs('frequencia.frequencia', operacao=Operacao.EXCLUSAO).count(), 1)


class IntegridadeEPermissoesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = criar_admin()
        cls.t = criar_treinador()
        cls.aluno = criar_aluno(treinador=cls.t)
        dar_matricula_vigente(cls.aluno, criar_plano())

    def test_registros_de_auditoria_sao_imutaveis(self):
        r = RegistroAuditoria.objects.first()
        r.operacao = 'EXCLUSAO'
        with self.assertRaises(RegistroImutavelError):
            r.save()
        with self.assertRaises(RegistroImutavelError):
            r.delete()
        with self.assertRaises(RegistroImutavelError):
            RegistroAuditoria.objects.all().update(usuario_email='x')
        with self.assertRaises(RegistroImutavelError):
            RegistroAuditoria.objects.all().delete()
        self.assertEqual(RegistroAuditoria.objects.first().operacao, Operacao.CRIACAO)

    def test_django_admin_e_somente_leitura(self):
        from django.contrib import admin as dj_admin
        from .admin import RegistroAuditoriaAdmin
        ma = RegistroAuditoriaAdmin(RegistroAuditoria, dj_admin.site)
        self.assertFalse(ma.has_add_permission(None))
        self.assertFalse(ma.has_change_permission(None))
        self.assertFalse(ma.has_delete_permission(None))

    def test_so_administrador_consulta(self):
        url = reverse('dashboard:auditoria')
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(url).status_code, 200)
        for usuario in (self.t.usuario, self.aluno.usuario):
            self.client.force_login(usuario)
            self.assertEqual(self.client.get(url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_tela_mostra_registros_e_filtra(self):
        self.client.force_login(self.admin)
        m = self.aluno.matriculas.get()
        self.client.post(reverse('dashboard:matricula_trancar', args=[m.pk]))
        r = self.client.get(reverse('dashboard:auditoria'))
        self.assertContains(r, 'Matrícula')
        self.assertContains(r, 'ATIVA')
        self.assertContains(r, 'TRANCADA')
        self.assertContains(r, self.admin.email)
        r = self.client.get(reverse('dashboard:auditoria'), {'operacao': 'ALTERACAO', 'modelo': 'planos.matricula'})
        self.assertEqual(r.context['pagina'].paginator.count, 1)
        r = self.client.get(reverse('dashboard:auditoria'), {'modelo': 'frequencia.frequencia'})
        self.assertContains(r, 'Nenhum registro de auditoria')
        r = self.client.get(reverse('dashboard:auditoria'), {'usuario': self.admin.email})
        self.assertEqual(r.context['pagina'].paginator.count, 1)
        r = self.client.get(reverse('dashboard:auditoria'), {'de': '2030-01-01', 'ate': '2030-01-02'})
        self.assertContains(r, 'Nenhum registro')

    def test_menu_do_admin_tem_auditoria(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('dashboard:inicio')), reverse('dashboard:auditoria'))

    def test_dados_sensiveis_nao_entram_no_registro(self):
        from .registro import tirar_foto
        foto = tirar_foto(self.aluno.matriculas.get())
        self.assertFalse(any('senha' in k or 'password' in k for k in foto))
        # usuários (com senha) não são auditados
        self.assertFalse(RegistroAuditoria.objects.filter(modelo__startswith='accounts.').exists())

    def test_cada_operacao_gera_exatamente_um_registro(self):
        m = self.aluno.matriculas.get()
        antes = RegistroAuditoria.objects.count()
        matriculas.trancar_matricula(m)
        self.assertEqual(RegistroAuditoria.objects.count(), antes + 1)

    def test_sinais_conectados_uma_unica_vez(self):
        from auditoria.registro import conectar_sinais
        conectar_sinais(); conectar_sinais()  # chamar de novo não pode duplicar
        antes = RegistroAuditoria.objects.count()
        matriculas.trancar_matricula(self.aluno.matriculas.get())
        self.assertEqual(RegistroAuditoria.objects.count(), antes + 1)


class VinculoAuditadoTests(TestCase):
    """RNF04 também cita o vínculo com o treinador (RN03): trocas ficam na trilha."""

    @classmethod
    def setUpTestData(cls):
        cls.t1 = criar_treinador()
        cls.t2 = criar_treinador('t2@teste.com', '000002-G/PI')
        cls.aluno = criar_aluno()

    def test_definir_e_trocar_treinador_sao_auditados(self):
        self.aluno.trocar_treinador(self.t1)
        criado = logs('accounts.historicovinculo').get()
        self.assertEqual(criado.operacao, Operacao.CRIACAO)
        self.assertEqual(criado.dados_depois['treinador_id'], self.t1.pk)

        self.aluno.trocar_treinador(self.t2)
        # o vínculo antigo foi fechado (alteração só de data_fim) e o novo foi criado
        self.assertEqual(logs('accounts.historicovinculo', operacao=Operacao.CRIACAO).count(), 2)
        fechado = logs('accounts.historicovinculo', operacao=Operacao.ALTERACAO).get()
        self.assertEqual(list(fechado.dados_depois), ['data_fim'])

    def test_trocar_para_o_mesmo_treinador_nao_gera_registro(self):
        self.aluno.trocar_treinador(self.t1)
        self.aluno.trocar_treinador(self.t1)
        self.assertEqual(logs('accounts.historicovinculo').count(), 1)
