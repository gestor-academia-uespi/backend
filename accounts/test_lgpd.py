"""RNF03: termo de consentimento LGPD (aceite obrigatório, registro com data, hora e versão, imutável)."""

import hashlib

from django.core.exceptions import ValidationError
from django.db import transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from config.imutavel import RegistroImutavelError

from .fabricas import criar_admin, criar_aluno, criar_plano, criar_treinador
from .lgpd import TERMO_VERSAO, hash_do_termo, registrar_consentimento, texto_do_termo
from .models import Aluno, ConsentimentoLGPD, Usuario
from .servicos import cadastrar_aluno, editar_aluno

CPF = '529.982.247-25'


def dados(**extra):
    d = {'nome': 'Maria Souza', 'email': 'maria@x.com', 'senha': 'SenhaForte#2026', 'senha_confirmacao': 'SenhaForte#2026',
         'cpf': CPF, 'data_nascimento': '1995-05-10', 'telefone': '(86) 99999-0000', 'consentimento_lgpd': 'on'}
    d.update(extra)
    return d


class AceiteNoCadastroTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = criar_admin()

    def setUp(self):
        self.client.force_login(self.admin)
        self.url = reverse('dashboard:aluno_novo')

    def test_aceite_e_gravado_com_data_hora_versao_e_responsavel(self):
        antes = timezone.now()
        r = self.client.post(self.url, dados(versao_termo=TERMO_VERSAO))
        aluno = Aluno.objects.get(cpf=CPF)
        self.assertRedirects(r, reverse('dashboard:aluno_detalhe', args=[aluno.pk]))
        self.assertTrue(aluno.consentimento_lgpd)
        c = aluno.consentimentos.get()
        self.assertTrue(c.aceito)
        self.assertEqual(c.versao_termo, TERMO_VERSAO)
        self.assertEqual(c.hash_termo, hash_do_termo())
        self.assertEqual(c.registrado_por, self.admin)
        self.assertTrue(antes <= c.registrado_em <= timezone.now())
        self.assertTrue(timezone.is_aware(c.registrado_em))

    def test_aceite_persiste_no_banco(self):
        self.client.post(self.url, dados())
        c = ConsentimentoLGPD.objects.get()  # relido do banco
        self.assertEqual(c.aluno.cpf, CPF)
        self.assertTrue(Aluno.objects.get(cpf=CPF).consentimento_lgpd)

    def test_sem_aceite_nao_cadastra_nada(self):
        r = self.client.post(self.url, dados(consentimento_lgpd=''))
        self.assertContains(r, 'consentimento LGPD é obrigatório')
        self.assertFalse(Aluno.objects.exists())
        self.assertFalse(Usuario.objects.filter(email='maria@x.com').exists())
        self.assertFalse(ConsentimentoLGPD.objects.exists())

    def test_versao_antiga_do_termo_e_recusada(self):
        r = self.client.post(self.url, dados(versao_termo='0.1'))
        self.assertContains(r, 'termo de consentimento foi atualizado')
        self.assertFalse(Aluno.objects.exists())

    def test_falha_depois_do_aceite_desfaz_o_registro(self):
        inativo = criar_plano('Velho', ativo=False)
        r = self.client.post(self.url, dados(plano=inativo.pk, data_inicio='2026-12-01'))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(ConsentimentoLGPD.objects.exists())  # rollback levou o aceite junto

    def test_formulario_mostra_o_termo(self):
        r = self.client.get(self.url)
        self.assertContains(r, 'Termo de consentimento para tratamento de dados pessoais')
        self.assertContains(r, f'versão {TERMO_VERSAO}')


class ServicoTests(TestCase):
    def test_servico_exige_aceite(self):
        with self.assertRaises(ValidationError):
            cadastrar_aluno(nome='A B', email='a@x.com', senha='x', cpf=CPF, data_nascimento='2000-01-01',
                            consentimento_lgpd=False)


    def test_revogar_e_aceitar_de_novo_cria_registros_novos(self):
        aluno = cadastrar_aluno(nome='Ana Lima', email='a@x.com', senha='SenhaForte#2026', cpf=CPF,
                                data_nascimento='2000-01-01', consentimento_lgpd=True)
        dados_edicao = dict(nome='Ana Lima', email='a@x.com', cpf=CPF, data_nascimento='2000-01-01', telefone='')
        editar_aluno(aluno, consentimento_lgpd=False, **dados_edicao)
        aluno.refresh_from_db()
        self.assertFalse(aluno.consentimento_lgpd)
        editar_aluno(aluno, consentimento_lgpd=True, **dados_edicao)
        self.assertEqual([c.aceito for c in aluno.consentimentos.order_by('pk')], [True, False, True])  # histórico completo

    def test_editar_sem_mudar_o_consentimento_nao_cria_registro(self):
        aluno = cadastrar_aluno(nome='Ana Lima', email='a@x.com', senha='SenhaForte#2026', cpf=CPF,
                                data_nascimento='2000-01-01', consentimento_lgpd=True)
        editar_aluno(aluno, nome='Ana Maria Lima', email='a@x.com', cpf=CPF, data_nascimento='2000-01-01',
                     telefone='123', consentimento_lgpd=True)
        self.assertEqual(aluno.consentimentos.count(), 1)

    def test_edicao_pelo_painel_registra_revogacao(self):
        admin = criar_admin()
        self.client.force_login(admin)
        self.client.post(reverse('dashboard:aluno_novo'), dados())
        aluno = Aluno.objects.get(cpf=CPF)
        base = {'nome': 'Maria Souza', 'email': 'maria@x.com', 'senha': '', 'senha_confirmacao': '', 'cpf': CPF,
                'data_nascimento': '1995-05-10', 'telefone': '', 'versao_termo': TERMO_VERSAO}
        self.client.post(reverse('dashboard:aluno_editar', args=[aluno.pk]), base)  # checkbox desmarcado
        aluno.refresh_from_db()
        self.assertFalse(aluno.consentimento_lgpd)
        ultimo = aluno.consentimentos.first()
        self.assertFalse(ultimo.aceito)
        self.assertEqual(ultimo.registrado_por, admin)
        self.assertContains(self.client.get(reverse('dashboard:aluno_detalhe', args=[aluno.pk])), 'Não aceito')


class ImutabilidadeTests(TestCase):
    def setUp(self):
        self.aluno = criar_aluno()
        self.registro = registrar_consentimento(self.aluno, aceito=True)

    def test_nao_altera_nem_apaga(self):
        self.registro.versao_termo = '9.9'
        with self.assertRaises(RegistroImutavelError):
            self.registro.save()
        with self.assertRaises(RegistroImutavelError):
            self.registro.delete()
        with self.assertRaises(RegistroImutavelError):
            ConsentimentoLGPD.objects.all().update(aceito=False)
        with self.assertRaises(RegistroImutavelError):
            ConsentimentoLGPD.objects.all().delete()
        self.registro.refresh_from_db()
        self.assertEqual(self.registro.versao_termo, TERMO_VERSAO)

    def test_aluno_com_consentimento_nao_pode_ser_apagado(self):
        # on_delete=PROTECT: o histórico de consentimento nunca fica órfão
        from django.db.models import ProtectedError
        with transaction.atomic(), self.assertRaises(ProtectedError):
            self.aluno.delete()

    def test_hash_confere_com_a_versao_do_termo(self):
        # Se este teste falhar, o TEXTO do termo mudou: troque TERMO_VERSAO em accounts/lgpd.py e
        # atualize o hash abaixo. Assim cada versão fica ligada a um texto exato.
        esperado = hashlib.sha256(' '.join(texto_do_termo().split()).encode('utf-8')).hexdigest()
        self.assertEqual(hash_do_termo(), esperado)
        self.assertEqual(TERMO_VERSAO, '1.0')
        self.assertEqual(hash_do_termo(), HASH_DA_VERSAO_1_0)


HASH_DA_VERSAO_1_0 = '82c6d951136c7bf22849e20a9d6675e7a7beb4ffc607aa1ee709c09c62dca206'


class TermoPublicoTests(TestCase):
    def test_pagina_do_termo_abre_sem_login(self):
        r = self.client.get('/termo-lgpd/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Direitos do titular')
        self.assertContains(r, f'versão {TERMO_VERSAO}')

    def test_aluno_ve_o_proprio_consentimento(self):
        aluno = criar_aluno()
        plano = criar_plano()
        from .fabricas import dar_matricula_vigente
        dar_matricula_vigente(aluno, plano)
        registrar_consentimento(aluno, aceito=True)
        self.client.force_login(aluno.usuario)
        r = self.client.get(reverse('area_aluno:dados'))
        self.assertContains(r, 'Aceito')
        self.assertContains(r, f'termo versão {TERMO_VERSAO}')

    def test_django_admin_nao_deixa_editar_o_aceite(self):
        from django.contrib import admin
        from .admin import AlunoAdmin
        self.assertIn('consentimento_lgpd', AlunoAdmin(Aluno, admin.site).readonly_fields)
