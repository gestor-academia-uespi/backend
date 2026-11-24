from datetime import date, datetime, timezone as fuso_utc

from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.fabricas import criar_aluno, criar_treinador

from .models import Frequencia


class FrequenciaTests(TestCase):

    def setUp(self):
        self.treinador = criar_treinador()
        self.aluno = criar_aluno(treinador=self.treinador)

    def registrar(self, momento):
        return Frequencia.objects.create(
            aluno=self.aluno, data_hora=momento, registrado_por=self.treinador.usuario)

    def test_data_usa_o_dia_local_e_nao_o_utc(self):
        # 02:30 UTC do dia 24 corresponde a 23:30 do dia 23 em São Paulo (UTC-3).
        frequencia = self.registrar(datetime(2026, 11, 24, 2, 30, tzinfo=fuso_utc.utc))
        self.assertEqual(frequencia.data, date(2026, 11, 23))

    def test_um_registro_por_aluno_por_dia(self):
        self.registrar(datetime(2026, 11, 23, 13, 0, tzinfo=fuso_utc.utc))  # 10:00 local
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.registrar(datetime(2026, 11, 23, 18, 0, tzinfo=fuso_utc.utc))  # 15:00 local, mesmo dia
