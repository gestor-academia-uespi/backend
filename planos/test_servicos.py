from datetime import date

from django.test import TestCase

from planos.servicos import adicionar_meses, vencimento_padrao
from accounts.fabricas import criar_plano


class DatasTests(TestCase):
    def test_adicionar_meses(self):
        self.assertEqual(adicionar_meses(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(adicionar_meses(date(2026, 11, 15), 3), date(2027, 2, 15))
        self.assertEqual(adicionar_meses(date(2026, 12, 1), 12), date(2027, 12, 1))

    def test_vencimento_padrao(self):
        self.assertEqual(vencimento_padrao(criar_plano(meses=1), date(2026, 3, 1)), date(2026, 3, 31))
        self.assertEqual(vencimento_padrao(criar_plano('Tri', 3), date(2026, 3, 1)), date(2026, 5, 31))
