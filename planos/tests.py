from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from accounts.fabricas import criar_aluno

from .models import Matricula, Plano

S = Matricula.Situacao


class MatriculaVigenciaTests(TestCase):
    """Regra de acesso do aluno (RN01/RN02) e situação calculada pela data (D10)."""

    def setUp(self):
        self.aluno = criar_aluno()
        self.plano = Plano.objects.create(nome='Mensal', duracao_meses=1, valor=Decimal('100.00'))
        self.hoje = timezone.localdate()

    def matricula(self, inicio, vencimento, situacao=S.ATIVA):
        return Matricula.objects.create(
            aluno=self.aluno, plano=self.plano,
            data_inicio=inicio, data_vencimento=vencimento, situacao=situacao)

    def test_vigencia_e_situacao_efetiva(self):
        d = timedelta
        casos = [
            # nome,               início,           vencimento,       situação,    vigente, efetiva
            ('em dia',            self.hoje - d(10), self.hoje + d(20), S.ATIVA,     True,  S.ATIVA),
            ('vence hoje',        self.hoje - d(30), self.hoje,         S.ATIVA,     True,  S.ATIVA),
            ('venceu ontem',      self.hoje - d(31), self.hoje - d(1),  S.ATIVA,     False, S.VENCIDA),
            ('ainda não começou', self.hoje + d(1),  self.hoje + d(31), S.ATIVA,     False, S.ATIVA),
            ('trancada',          self.hoje - d(10), self.hoje + d(20), S.TRANCADA,  False, S.TRANCADA),
            ('cancelada',         self.hoje - d(10), self.hoje + d(20), S.CANCELADA, False, S.CANCELADA),
        ]
        for nome, inicio, vencimento, situacao, vigente, efetiva in casos:
            with self.subTest(nome):
                m = self.matricula(inicio, vencimento, situacao)
                self.assertEqual(m.esta_vigente(), vigente)
                self.assertEqual(m.situacao_efetiva, efetiva)
                # a consulta ao banco usa a mesma regra do método
                self.assertEqual(Matricula.objects.vigentes().filter(pk=m.pk).exists(), vigente)

    def test_bloqueio_e_desbloqueio_automaticos(self):
        self.assertFalse(self.aluno.tem_matricula_vigente())  # sem matrícula: bloqueado
        self.matricula(self.hoje - timedelta(days=60), self.hoje - timedelta(days=1))
        self.assertFalse(self.aluno.tem_matricula_vigente())  # vencida: bloqueado
        self.matricula(self.hoje, self.hoje + timedelta(days=30))  # renovação (nova matrícula)
        self.assertTrue(self.aluno.tem_matricula_vigente())   # liberado sem nenhuma ação extra
