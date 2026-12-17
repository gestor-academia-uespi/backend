from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.fabricas import criar_admin, criar_aluno, criar_treinador, dar_matricula_vigente
from frequencia.models import Frequencia
from frequencia.servicos import registrar_presencas


class PresencaAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = criar_admin()
        cls.treinador = criar_treinador()
        cls.aluno = criar_aluno(treinador=cls.treinador)
        dar_matricula_vigente(cls.aluno)

    def setUp(self):
        self.client.force_login(self.admin)
        self.url = reverse('dashboard:frequencia')
        self.data = timezone.localdate() - timedelta(days=1)
        self.dados = {'aluno': self.aluno.pk, 'data': self.data.isoformat(), 'hora': '09:30'}

    def test_tela_admin(self):
        self.assertContains(self.client.get(self.url), 'Registrar presença')

    def test_registro_com_horario(self):
        self.assertRedirects(self.client.post(self.url, self.dados), self.url)
        registro = Frequencia.objects.get(aluno=self.aluno)
        self.assertEqual(registro.data, self.data)
        self.assertEqual(timezone.localtime(registro.data_hora).strftime('%H:%M'), '09:30')
        self.assertEqual(registro.registrado_por, self.admin)

    def test_duplicidade_admin(self):
        self.client.post(self.url, self.dados)
        self.client.post(self.url, self.dados)
        self.assertEqual(Frequencia.objects.count(), 1)

    def test_duplicidade_treinador_admin(self):
        registrar_presencas([self.aluno], self.data, self.treinador.usuario)
        self.client.post(self.url, self.dados)
        self.assertEqual(Frequencia.objects.count(), 1)

    def test_duplicidade_admin_treinador(self):
        self.client.post(self.url, self.dados)
        resultado = registrar_presencas([self.aluno], self.data, self.treinador.usuario)
        self.assertEqual(resultado.ja_presentes, [self.aluno])
        self.assertEqual(Frequencia.objects.count(), 1)

    def test_dias_distintos(self):
        self.client.post(self.url, self.dados)
        self.client.post(self.url, {**self.dados, 'data': (self.data - timedelta(days=1)).isoformat()})
        self.assertEqual(Frequencia.objects.count(), 2)

    def test_perfis_sem_acesso(self):
        for usuario in (self.aluno.usuario, self.treinador.usuario):
            self.client.force_login(usuario)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.assertEqual(self.client.post(self.url, self.dados).status_code, 403)
        self.assertFalse(Frequencia.objects.exists())

    def test_anonimo(self):
        self.client.logout()
        self.assertEqual(self.client.post(self.url, self.dados).status_code, 302)
        self.assertFalse(Frequencia.objects.exists())

    def test_data_futura(self):
        self.client.post(self.url, {**self.dados, 'data': (timezone.localdate() + timedelta(days=1)).isoformat()})
        self.assertFalse(Frequencia.objects.exists())

    def test_hora_invalida(self):
        self.client.post(self.url, {**self.dados, 'hora': '25:00'})
        self.assertFalse(Frequencia.objects.exists())

    def test_sem_matricula(self):
        aluno = criar_aluno(email='sem@teste.com', cpf='222.222.222-22')
        self.client.post(self.url, {**self.dados, 'aluno': aluno.pk})
        self.assertFalse(Frequencia.objects.exists())
