from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.fabricas import criar_aluno, criar_plano, criar_treinador, dar_matricula_vigente
from frequencia.models import Frequencia
from treinos.models import FichaTreino


class AreaTreinadorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = criar_treinador(); cls.t2 = criar_treinador('t2@x.com', '000002-G/PI')
        plano = criar_plano(); hoje = timezone.localdate()
        cls.ana = criar_aluno('ana@x.com', '529.982.247-25', cls.t); cls.ana.usuario.first_name = 'Ana'; cls.ana.usuario.save()
        cls.bia = criar_aluno('bia@x.com', '390.533.447-05', cls.t); cls.bia.usuario.first_name = 'Bia'; cls.bia.usuario.save()
        cls.cris = criar_aluno('cris@x.com', '123.456.789-09', cls.t)
        cls.alheio = criar_aluno('z@x.com', '111.444.777-35', cls.t2)
        for a in (cls.ana, cls.bia, cls.cris, cls.alheio):
            dar_matricula_vigente(a, plano)
        FichaTreino.objects.create(aluno=cls.ana, treinador=cls.t, data_validade=hoje + timedelta(days=3))   # a vencer
        FichaTreino.objects.create(aluno=cls.bia, treinador=cls.t, data_validade=hoje - timedelta(days=2))   # vencida
        FichaTreino.objects.create(aluno=cls.alheio, treinador=cls.t2, data_validade=hoje - timedelta(days=9))
        Frequencia.objects.create(aluno=cls.ana, registrado_por=cls.t.usuario)

    def setUp(self):
        self.client.force_login(self.t.usuario)

    def test_dashboard(self):
        r = self.client.get(reverse('area_treinador:inicio'))
        self.assertEqual(r.context['total_alunos'], 3); self.assertEqual(r.context['presencas_hoje'], 1)
        self.assertEqual(len(r.context['a_vencer']), 1); self.assertEqual(len(r.context['vencidas']), 1)
        self.assertEqual([a.pk for a in r.context['sem_ficha']], [self.cris.pk])  # cris não tem ficha

    def test_lista_so_meus_alunos_com_dados(self):
        r = self.client.get(reverse('area_treinador:alunos'))
        self.assertEqual(len(r.context['alunos']), 3); self.assertNotContains(r, 'z@x.com')
        ana = next(a for a in r.context['alunos'] if a.pk == self.ana.pk)
        self.assertIsNotNone(ana.ultima_presenca); self.assertEqual(ana.ficha_ativa.dias_para_vencer(), 3)
        self.assertEqual(len(self.client.get(reverse('area_treinador:alunos'), {'q': 'ana'}).context['alunos']), 1)

    def test_detalhe_proprio_ok_e_alheio_404(self):
        self.assertEqual(self.client.get(reverse('area_treinador:aluno_detalhe', args=[self.ana.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('area_treinador:aluno_detalhe', args=[self.alheio.pk])).status_code, 404)

    def test_detalhe_nao_expoe_cpf(self):
        self.assertNotContains(self.client.get(reverse('area_treinador:aluno_detalhe', args=[self.ana.pk])), '529.982.247-25')

    def test_aluno_trocado_some_da_lista(self):
        self.ana.trocar_treinador(self.t2)
        self.assertEqual(len(self.client.get(reverse('area_treinador:alunos')).context['alunos']), 2)
        self.assertEqual(self.client.get(reverse('area_treinador:aluno_detalhe', args=[self.ana.pk])).status_code, 404)

    def test_aluno_inativo_sai_das_listas(self):
        self.cris.usuario.is_active = False; self.cris.usuario.save()
        self.assertEqual(len(self.client.get(reverse('area_treinador:alunos')).context['alunos']), 2)

    def test_avisos_e_telas(self):
        for url in ('area_treinador:avisos', 'treinos:lista', 'frequencia:registrar', 'frequencia:historico'):
            self.assertEqual(self.client.get(reverse(url)).status_code, 200)
        r = self.client.get(reverse('area_treinador:avisos'))
        self.assertEqual(len(r.context['vencidas']), 1); self.assertEqual(len(r.context['sem_ficha']), 1)
