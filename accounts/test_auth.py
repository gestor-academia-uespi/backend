import re

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .fabricas import SENHA, criar_admin, criar_aluno, criar_treinador


class LoginTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = criar_admin()
        cls.treinador = criar_treinador()
        cls.aluno = criar_aluno()

    def entrar(self, email, senha=SENHA, **extra):
        return self.client.post(reverse('accounts:entrar'), {'email': email, 'senha': senha, **extra})

    def test_pagina_de_login_abre(self):
        self.assertEqual(self.client.get('/entrar/').status_code, 200)

    def test_redireciona_por_perfil(self):
        casos = [(self.admin, '/painel/'), (self.treinador.usuario, '/treinador/'), (self.aluno.usuario, '/aluno/')]
        for usuario, destino in casos:
            with self.subTest(perfil=usuario.perfil):
                self.client.logout()
                self.assertRedirects(self.entrar(usuario.email), destino, fetch_redirect_response=False)

    def test_email_sem_diferenciar_maiusculas(self):
        self.assertEqual(self.entrar(self.aluno.usuario.email.upper()).status_code, 302)

    def test_credenciais_invalidas(self):
        r = self.entrar(self.aluno.usuario.email, 'errada')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'E-mail ou senha incorretos')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_usuario_inativo_nao_entra_e_recebe_aviso(self):
        self.aluno.usuario.is_active = False
        self.aluno.usuario.save()
        r = self.entrar(self.aluno.usuario.email)
        self.assertContains(r, 'conta está inativa')
        self.assertNotIn('_auth_user_id', self.client.session)
        # senha errada de conta inativa não revela que ela existe
        self.assertContains(self.entrar(self.aluno.usuario.email, 'errada'), 'E-mail ou senha incorretos')

    def test_ja_autenticado_vai_para_o_painel(self):
        self.client.force_login(self.treinador.usuario)
        self.assertRedirects(self.client.get('/entrar/'), '/treinador/', fetch_redirect_response=False)

    def test_next_so_vale_para_a_area_do_perfil(self):
        r = self.entrar(self.aluno.usuario.email, next='/painel/alunos/')
        self.assertRedirects(r, '/aluno/', fetch_redirect_response=False)
        self.client.logout()
        r = self.entrar(self.aluno.usuario.email, next='/aluno/ficha/')
        self.assertRedirects(r, '/aluno/ficha/', fetch_redirect_response=False)
        self.client.logout()
        r = self.entrar(self.aluno.usuario.email, next='https://site-malicioso.com/aluno/')
        self.assertRedirects(r, '/aluno/', fetch_redirect_response=False)

    def test_logout_so_por_post(self):
        self.client.force_login(self.aluno.usuario)
        self.client.get('/sair/')
        self.assertIn('_auth_user_id', self.client.session)
        r = self.client.post('/sair/')
        self.assertRedirects(r, '/entrar/', fetch_redirect_response=False)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_anonimo_vai_para_login_em_cada_area(self):
        for url in ('/painel/', '/treinador/', '/aluno/', '/treinador/fichas/', '/treinador/frequencia/'):
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 302)
                self.assertTrue(r['Location'].startswith('/entrar/'))

    def test_perfis_nao_acessam_areas_alheias(self):
        matriz = {
            self.admin: ['/treinador/', '/aluno/'],
            self.treinador.usuario: ['/painel/', '/aluno/'],
            self.aluno.usuario: ['/painel/', '/treinador/', '/treinador/fichas/', '/treinador/frequencia/'],
        }
        for usuario, urls in matriz.items():
            self.client.force_login(usuario)
            for url in urls:
                with self.subTest(perfil=usuario.perfil, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)


class SenhaTests(TestCase):
    def test_recuperar_e_redefinir_senha(self):
        aluno = criar_aluno()
        r = self.client.post(reverse('accounts:senha_recuperar'), {'email': aluno.usuario.email})
        self.assertRedirects(r, reverse('accounts:senha_recuperar_enviado'))
        self.assertEqual(len(mail.outbox), 1)
        link = re.search(r'http://testserver(/senha/redefinir/\S+)', mail.outbox[0].body).group(1)
        r = self.client.get(link, follow=True)  # o Django troca o token por "set-password"
        r = self.client.post(r.redirect_chain[-1][0], {'new_password1': 'NovaSenha#2026x', 'new_password2': 'NovaSenha#2026x'})
        self.assertRedirects(r, reverse('accounts:senha_redefinir_concluido'))
        self.assertTrue(self.client.login(email=aluno.usuario.email, password='NovaSenha#2026x'))

    def test_email_desconhecido_nao_envia_nem_revela(self):
        r = self.client.post(reverse('accounts:senha_recuperar'), {'email': 'ninguem@x.com'})
        self.assertRedirects(r, reverse('accounts:senha_recuperar_enviado'))
        self.assertEqual(len(mail.outbox), 0)

    def test_inativo_nao_recebe_link(self):
        aluno = criar_aluno()
        aluno.usuario.is_active = False
        aluno.usuario.save()
        self.client.post(reverse('accounts:senha_recuperar'), {'email': aluno.usuario.email})
        self.assertEqual(len(mail.outbox), 0)

    def test_alterar_senha_logado(self):
        aluno = criar_aluno()
        self.client.force_login(aluno.usuario)
        r = self.client.post(reverse('accounts:senha_alterar'), {
            'old_password': SENHA, 'new_password1': 'OutraSenha#2026y', 'new_password2': 'OutraSenha#2026y'})
        self.assertRedirects(r, reverse('accounts:senha_alterar_concluido'))


class RaizTests(TestCase):
    """A rota '/' abre o login; quem já está logado vai para o painel do seu perfil."""

    def test_login_pela_raiz_e_redirecionamento_por_perfil(self):
        casos = [(criar_admin(), '/painel/'), (criar_treinador().usuario, '/treinador/'), (criar_aluno().usuario, '/aluno/')]
        for usuario, destino in casos:
            with self.subTest(perfil=usuario.perfil):
                self.client.logout()
                r = self.client.post('/', {'email': usuario.email, 'senha': SENHA})
                self.assertRedirects(r, destino, fetch_redirect_response=False)

    def test_raiz_com_credencial_errada_mostra_erro(self):
        r = self.client.post('/', {'email': 'x@x.com', 'senha': 'errada'})
        self.assertContains(r, 'E-mail ou senha incorretos')

    def test_autenticado_na_raiz_vai_para_o_painel(self):
        for usuario, destino in [(criar_admin(), '/painel/'), (criar_treinador().usuario, '/treinador/'), (criar_aluno().usuario, '/aluno/')]:
            self.client.force_login(usuario)
            self.assertRedirects(self.client.get('/'), destino, fetch_redirect_response=False)

    def test_logout_volta_para_o_login_e_raiz_continua_login(self):
        aluno = criar_aluno()
        self.client.force_login(aluno.usuario)
        self.assertRedirects(self.client.post('/sair/'), '/entrar/', fetch_redirect_response=False)
        self.assertTemplateUsed(self.client.get('/'), 'accounts/entrar.html')

    def test_entrar_continua_funcionando(self):
        self.assertTemplateUsed(self.client.get('/entrar/'), 'accounts/entrar.html')

    def test_permissoes_continuam(self):
        self.client.force_login(criar_aluno().usuario)
        self.assertEqual(self.client.get('/painel/').status_code, 403)
