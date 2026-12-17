import re

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from accounts.fabricas import SENHA, criar_aluno, criar_treinador
from accounts.models import Usuario

# Nome da rota -> template que ela deve usar
ROTAS = {
    'inicio': 'dashboard/index.html',
    'alunos': 'dashboard/alunos.html',
    'matriculas': 'dashboard/matriculas.html',
    'planos': 'dashboard/planos.html',
    'exercicios': 'dashboard/exercicios.html',
    'financeiro': 'dashboard/financeiro.html',
    'treinos': 'dashboard/treinos.html',
    'relatorios': 'dashboard/pagina.html',
    'configuracoes': 'dashboard/configuracoes.html',
}


class PainelAdministradorTests(TestCase):
    """Painel do administrador (frontend Impulse Fit): acesso, menu e arquivos estáticos."""

    @classmethod
    def setUpTestData(cls):
        cls.administrador = Usuario.objects.create_user(
            email='admin@teste.com', password=SENHA, perfil=Usuario.Perfil.ADMIN)
        cls.treinador = criar_treinador()
        cls.aluno = criar_aluno()

    def url(self, nome):
        return reverse(f'dashboard:{nome}')

    def abrir_todas_as_paginas(self):
        self.client.force_login(self.administrador)
        return {nome: self.client.get(self.url(nome)) for nome in ROTAS}

    def test_anonimo_vai_para_o_login(self):
        for nome in ROTAS:
            with self.subTest(rota=nome):
                resposta = self.client.get(self.url(nome))
                self.assertEqual(resposta.status_code, 302)
                self.assertTrue(resposta.url.startswith(settings.LOGIN_URL))

    def test_aluno_e_treinador_recebem_403(self):
        for usuario in (self.aluno.usuario, self.treinador.usuario):
            self.client.force_login(usuario)
            for nome in ROTAS:
                with self.subTest(perfil=usuario.perfil, rota=nome):
                    self.assertEqual(self.client.get(self.url(nome)).status_code, 403)

    def test_administrador_abre_todas_as_paginas(self):
        for nome, resposta in self.abrir_todas_as_paginas().items():
            with self.subTest(rota=nome):
                self.assertEqual(resposta.status_code, 200)
                self.assertTemplateUsed(resposta, ROTAS[nome])
                self.assertContains(resposta, 'Impulse Fit')

    def test_menu_lateral_aponta_para_todas_as_rotas(self):
        for pagina, resposta in self.abrir_todas_as_paginas().items():
            for destino in ROTAS:
                with self.subTest(pagina=pagina, destino=destino):
                    self.assertContains(resposta, f'href="{self.url(destino)}"')

    def test_arquivos_estaticos_referenciados_existem(self):
        # Pega todo href/src que aponta para /static/ e confirma que o arquivo existe.
        for pagina, resposta in self.abrir_todas_as_paginas().items():
            referencias = re.findall(r'(?:href|src)="/static/([^"?]+)', resposta.content.decode())
            with self.subTest(pagina=pagina):
                self.assertTrue(referencias, 'a página não referencia nenhum arquivo estático')
                for caminho in referencias:
                    self.assertIsNotNone(finders.find(caminho), f'arquivo estático ausente: {caminho}')
