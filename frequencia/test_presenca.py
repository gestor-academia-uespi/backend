from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.fabricas import criar_aluno, criar_plano, criar_treinador, dar_matricula_vigente
from frequencia.models import Frequencia
from frequencia.servicos import registrar_presencas


class PresencaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = criar_treinador(); cls.t2 = criar_treinador('t2@x.com', '000002-G/PI')
        cls.a = criar_aluno('a@x.com', '529.982.247-25', cls.t); cls.b = criar_aluno('b@x.com', '390.533.447-05', cls.t)
        cls.vencido = criar_aluno('v@x.com', '123.456.789-09', cls.t)
        cls.alheio = criar_aluno('z@x.com', '111.444.777-35', cls.t2)
        plano = criar_plano()
        for al in (cls.a, cls.b, cls.alheio):
            dar_matricula_vigente(al, plano)
        dar_matricula_vigente(cls.vencido, plano, dias_restantes=-3)
        cls.hoje = timezone.localdate()

    def setUp(self):
        self.client.force_login(self.t.usuario)

    def test_registrar_em_lote(self):
        r = self.client.post(reverse('frequencia:registrar'), {'data': self.hoje.isoformat(), 'alunos': [self.a.pk, self.b.pk]})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Frequencia.objects.count(), 2)
        f = Frequencia.objects.get(aluno=self.a); self.assertEqual(f.registrado_por, self.t.usuario); self.assertEqual(f.data, self.hoje)

    def test_sem_duplicar_no_mesmo_dia(self):
        dados = {'data': self.hoje.isoformat(), 'alunos': [self.a.pk]}
        self.client.post(reverse('frequencia:registrar'), dados)
        r = self.client.post(reverse('frequencia:registrar'), dados, follow=True)
        self.assertEqual(Frequencia.objects.filter(aluno=self.a).count(), 1); self.assertContains(r, 'Já tinham presença')

    def test_bloqueia_matricula_vencida(self):
        r = self.client.post(reverse('frequencia:registrar'), {'data': self.hoje.isoformat(), 'alunos': [self.vencido.pk]}, follow=True)
        self.assertFalse(Frequencia.objects.exists()); self.assertContains(r, 'Sem matrícula vigente')

    def test_ignora_aluno_de_outro_treinador(self):
        self.client.post(reverse('frequencia:registrar'), {'data': self.hoje.isoformat(), 'alunos': [self.alheio.pk, self.a.pk]})
        self.assertFalse(Frequencia.objects.filter(aluno=self.alheio).exists()); self.assertTrue(Frequencia.objects.filter(aluno=self.a).exists())

    def test_data_futura_recusada_e_data_passada_aceita(self):
        amanha = self.hoje + timedelta(days=1)
        self.client.post(reverse('frequencia:registrar'), {'data': amanha.isoformat(), 'alunos': [self.a.pk]})
        self.assertFalse(Frequencia.objects.exists())
        ontem = self.hoje - timedelta(days=1)
        self.client.post(reverse('frequencia:registrar'), {'data': ontem.isoformat(), 'alunos': [self.a.pk]})
        self.assertEqual(Frequencia.objects.get().data, ontem)

    def test_nenhum_marcado(self):
        r = self.client.post(reverse('frequencia:registrar'), {'data': self.hoje.isoformat()}, follow=True)
        self.assertContains(r, 'Marque ao menos um aluno')

    def test_tela_lista_so_meus_alunos_e_marca_quem_ja_esta(self):
        Frequencia.objects.create(aluno=self.a, registrado_por=self.t.usuario)
        r = self.client.get(reverse('frequencia:registrar'))
        self.assertEqual({x.pk for x in r.context['alunos']}, {self.a.pk, self.b.pk, self.vencido.pk})
        self.assertContains(r, 'Presente às'); self.assertContains(r, 'Sem matrícula vigente')

    def test_historico_filtra_periodo_e_aluno(self):
        Frequencia.objects.create(aluno=self.a, registrado_por=self.t.usuario, data_hora=timezone.now() - timedelta(days=40))
        Frequencia.objects.create(aluno=self.a, registrado_por=self.t.usuario)
        Frequencia.objects.create(aluno=self.b, registrado_por=self.t.usuario)
        Frequencia.objects.create(aluno=self.alheio, registrado_por=self.t2.usuario)
        r = self.client.get(reverse('frequencia:historico')); self.assertEqual(r.context['total'], 2)  # 30 dias, sem o aluno alheio
        r = self.client.get(reverse('frequencia:historico'), {'aluno': self.a.pk, 'inicio': (self.hoje - timedelta(days=60)).isoformat(), 'fim': self.hoje.isoformat()})
        self.assertEqual(r.context['total'], 2)
        r = self.client.get(reverse('frequencia:historico'), {'aluno': self.alheio.pk})
        self.assertContains(r, 'precisa ser um dos seus'); self.assertEqual(r.context['total'], 2)

    def test_fuso_horario_preservado(self):
        # 02:30 UTC do dia 24 ainda é dia 23 em São Paulo
        from datetime import datetime, timezone as tz
        f = Frequencia.objects.create(aluno=self.a, registrado_por=self.t.usuario, data_hora=datetime(2026, 11, 24, 2, 30, tzinfo=tz.utc))
        self.assertEqual(str(f.data), '2026-11-23')

    def test_servico_registra_em_transacao(self):
        r = registrar_presencas([self.a, self.vencido], self.hoje, self.t.usuario)
        self.assertEqual(len(r.registrados), 1); self.assertEqual(len(r.sem_matricula), 1)
