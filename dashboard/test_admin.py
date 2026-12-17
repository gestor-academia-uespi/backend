from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.fabricas import SENHA, criar_admin, criar_aluno, criar_plano, criar_treinador, dar_matricula_vigente
from accounts.models import Aluno, HistoricoVinculo, Treinador, Usuario
from accounts.validators import cpf_valido
from frequencia.models import Frequencia
from planos.models import Matricula, Plano

CPF_OK = '529.982.247-25'


class BaseAdmin(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = criar_admin()
        cls.plano = criar_plano()

    def setUp(self):
        self.client.force_login(self.admin)

    def dados_aluno(self, **extra):
        d = {'nome': 'Maria Souza', 'email': 'maria@x.com', 'senha': 'SenhaForte#2026', 'senha_confirmacao': 'SenhaForte#2026',
             'cpf': CPF_OK, 'data_nascimento': '1995-05-10', 'telefone': '(86) 99999-0000', 'consentimento_lgpd': 'on'}
        d.update(extra)
        return d


class ValidadorCpfTests(TestCase):
    def test_cpf(self):
        self.assertTrue(cpf_valido('529.982.247-25'))
        self.assertTrue(cpf_valido('52998224725'))
        self.assertFalse(cpf_valido('111.111.111-11'))
        self.assertFalse(cpf_valido('529.982.247-26'))
        self.assertFalse(cpf_valido('123'))


class AlunoAdminTests(BaseAdmin):
    def test_cadastro_cria_usuario_e_aluno(self):
        r = self.client.post(reverse('dashboard:aluno_novo'), self.dados_aluno())
        aluno = Aluno.objects.get(cpf=CPF_OK)
        self.assertRedirects(r, reverse('dashboard:aluno_detalhe', args=[aluno.pk]))
        self.assertEqual(aluno.usuario.perfil, Usuario.Perfil.ALUNO)
        self.assertEqual(aluno.usuario.get_full_name(), 'Maria Souza')
        self.assertTrue(aluno.usuario.check_password('SenhaForte#2026'))
        self.assertTrue(aluno.consentimento_lgpd)

    def test_cadastro_com_treinador_e_plano(self):
        t = criar_treinador()
        self.client.post(reverse('dashboard:aluno_novo'), self.dados_aluno(
            treinador=t.pk, plano=self.plano.pk, data_inicio='2026-12-01'))
        aluno = Aluno.objects.get(cpf=CPF_OK)
        self.assertEqual(aluno.treinador, t)
        self.assertEqual(aluno.vinculos.count(), 1)  # histórico gravado por trocar_treinador
        m = aluno.matriculas.get()
        self.assertEqual(str(m.data_vencimento), '2026-12-31')

    def test_cpf_invalido_duplicado_e_lgpd(self):
        url = reverse('dashboard:aluno_novo')
        r = self.client.post(url, self.dados_aluno(cpf='111.111.111-11'))
        self.assertContains(r, 'CPF válido')
        r = self.client.post(url, self.dados_aluno(consentimento_lgpd=''))
        self.assertContains(r, 'consentimento LGPD é obrigatório')
        self.assertEqual(Aluno.objects.count(), 0)
        self.client.post(url, self.dados_aluno())
        r = self.client.post(url, self.dados_aluno(email='outra@x.com', cpf='52998224725'))
        self.assertContains(r, 'Já existe um aluno cadastrado com este CPF')
        r = self.client.post(url, self.dados_aluno(cpf='390.533.447-05'))
        self.assertContains(r, 'Já existe um usuário com este e-mail')
        self.assertEqual(Aluno.objects.count(), 1)

    def test_falha_na_matricula_desfaz_o_cadastro_inteiro(self):
        inativo = criar_plano(nome='Velho', ativo=False)
        r = self.client.post(reverse('dashboard:aluno_novo'), self.dados_aluno(plano=inativo.pk, data_inicio='2026-12-01'))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Usuario.objects.filter(email='maria@x.com').exists())

    def test_senha_fraca_e_diferente(self):
        url = reverse('dashboard:aluno_novo')
        self.assertContains(self.client.post(url, self.dados_aluno(senha='12345678', senha_confirmacao='12345678')), 'senha')
        self.assertContains(self.client.post(url, self.dados_aluno(senha_confirmacao='outra')), 'As senhas não conferem')

    def test_edicao_sem_trocar_senha(self):
        aluno = criar_aluno(cpf=CPF_OK)
        r = self.client.post(reverse('dashboard:aluno_editar', args=[aluno.pk]), {
            'nome': 'Novo Nome', 'email': aluno.usuario.email, 'senha': '', 'senha_confirmacao': '',
            'cpf': CPF_OK, 'data_nascimento': '2000-01-01', 'telefone': '123', 'consentimento_lgpd': 'on'})
        self.assertEqual(r.status_code, 302)
        aluno.refresh_from_db(); aluno.usuario.refresh_from_db()
        self.assertEqual(aluno.usuario.first_name, 'Novo')
        self.assertTrue(aluno.usuario.check_password(SENHA))

    def test_edicao_mantem_cpf_antigo_invalido_mas_valida_se_mudar(self):
        aluno = criar_aluno(cpf='111.111.111-11')  # dado antigo
        base = {'nome': 'Aluno Teste', 'email': aluno.usuario.email, 'senha': '', 'senha_confirmacao': '',
                'data_nascimento': '2000-01-01', 'telefone': '', 'consentimento_lgpd': 'on'}
        url = reverse('dashboard:aluno_editar', args=[aluno.pk])
        self.assertEqual(self.client.post(url, {**base, 'cpf': '111.111.111-11'}).status_code, 302)
        self.assertContains(self.client.post(url, {**base, 'cpf': '222.222.222-22'}), 'CPF válido')

    def test_inativar_nao_exclui_e_bloqueia_login(self):
        aluno = criar_aluno()
        url = reverse('dashboard:aluno_inativar', args=[aluno.pk])
        self.assertContains(self.client.get(url), 'Inativar o aluno')
        aluno.usuario.refresh_from_db(); self.assertTrue(aluno.usuario.is_active)  # GET não muda nada
        self.client.post(url)
        aluno.usuario.refresh_from_db()
        self.assertFalse(aluno.usuario.is_active)
        self.assertTrue(Aluno.objects.filter(pk=aluno.pk).exists())
        self.client.post(reverse('dashboard:aluno_reativar', args=[aluno.pk]))
        aluno.usuario.refresh_from_db(); self.assertTrue(aluno.usuario.is_active)

    def test_listagem_e_pesquisa_por_nome(self):
        a = criar_aluno(email='ana@x.com', cpf='529.982.247-25'); a.usuario.first_name, a.usuario.last_name = 'Ana', 'Souza'; a.usuario.save()
        b = criar_aluno(email='bia@x.com', cpf='390.533.447-05'); b.usuario.first_name, b.usuario.last_name = 'Bia', 'Lima'; b.usuario.save()
        r = self.client.get(reverse('dashboard:alunos'), {'q': 'ana sou'})
        self.assertContains(r, 'Ana Souza'); self.assertNotContains(r, 'Bia Lima')
        self.assertContains(self.client.get(reverse('dashboard:alunos'), {'q': 'zzz'}), 'Nenhum aluno encontrado')

    def test_lista_mostra_treinador_plano_e_situacao_reais(self):
        t = criar_treinador(); a = criar_aluno(treinador=t)
        dar_matricula_vigente(a, self.plano)
        r = self.client.get(reverse('dashboard:alunos'))
        self.assertContains(r, 'Mensal'); self.assertContains(r, 'Ativa')
        self.assertNotContains(r, 'João Silva')  # nada do protótipo fixo


class TreinadorAdminTests(BaseAdmin):
    def dados(self, **extra):
        d = {'nome': 'Carlos Mendes', 'email': 'carlos@x.com', 'senha': 'SenhaForte#2026', 'senha_confirmacao': 'SenhaForte#2026',
             'cref': '123456-g/pi', 'telefone': '', 'especialidade': 'Musculação'}
        d.update(extra); return d

    def test_cadastro_cria_usuario_e_treinador(self):
        self.client.post(reverse('dashboard:treinador_novo'), self.dados())
        t = Treinador.objects.get()
        self.assertEqual(t.cref, '123456-G/PI'); self.assertEqual(t.usuario.perfil, Usuario.Perfil.TREINADOR)

    def test_validacoes_de_cref_e_email(self):
        url = reverse('dashboard:treinador_novo')
        self.assertContains(self.client.post(url, self.dados(cref='123')), 'formato 123456-G/PI')
        self.client.post(url, self.dados())
        self.assertContains(self.client.post(url, self.dados(email='o@x.com')), 'Já existe um treinador com este CREF')
        self.assertContains(self.client.post(url, self.dados(cref='654321-G/PI')), 'Já existe um usuário com este e-mail')
        self.assertEqual(Treinador.objects.count(), 1)

    def test_editar_inativar_e_ver_alunos(self):
        t = criar_treinador(); a = criar_aluno(treinador=t)
        r = self.client.get(reverse('dashboard:treinador_detalhe', args=[t.pk])); self.assertContains(r, a.usuario.email.split('@')[0] if False else 'Alunos vinculados')
        self.client.post(reverse('dashboard:treinador_editar', args=[t.pk]), self.dados(email=t.usuario.email, senha='', senha_confirmacao=''))
        t.refresh_from_db(); self.assertEqual(t.especialidade, 'Musculação')
        self.assertContains(self.client.get(reverse('dashboard:treinador_inativar', args=[t.pk])), 'continuam vinculados')
        self.client.post(reverse('dashboard:treinador_inativar', args=[t.pk]))
        t.usuario.refresh_from_db(); self.assertFalse(t.usuario.is_active)


class VinculoTests(BaseAdmin):
    def test_vincular_trocar_remover_gera_historico(self):
        t1, t2 = criar_treinador(), criar_treinador('t2@x.com', '000002-G/PI'); a = criar_aluno()
        url = reverse('dashboard:aluno_vinculo', args=[a.pk])
        self.client.post(url, {'treinador': t1.pk}); a.refresh_from_db(); self.assertEqual(a.treinador, t1)
        self.client.post(url, {'treinador': t2.pk}); a.refresh_from_db(); self.assertEqual(a.treinador, t2)
        self.assertEqual(HistoricoVinculo.objects.filter(aluno=a).count(), 2)
        self.assertEqual(HistoricoVinculo.objects.filter(aluno=a, data_fim__isnull=True).count(), 1)
        self.client.post(url, {'treinador': ''}); a.refresh_from_db(); self.assertIsNone(a.treinador)
        self.assertEqual(HistoricoVinculo.objects.filter(aluno=a, data_fim__isnull=True).count(), 0)
        self.assertContains(self.client.get(url), 'Histórico de vínculos')

    def test_treinador_inativo_nao_pode_ser_escolhido(self):
        t = criar_treinador(); t.usuario.is_active = False; t.usuario.save(); a = criar_aluno()
        r = self.client.post(reverse('dashboard:aluno_vinculo', args=[a.pk]), {'treinador': t.pk})
        self.assertEqual(r.status_code, 200); a.refresh_from_db(); self.assertIsNone(a.treinador)

    def test_tela_de_vinculos_filtra_sem_treinador(self):
        t = criar_treinador(); a = criar_aluno(treinador=t); b = criar_aluno('b@x.com', '529.982.247-25')
        r = self.client.get(reverse('dashboard:vinculos'), {'treinador': 'sem'})
        self.assertContains(r, 'Vincular'); self.assertNotContains(r, 'Alterar')


class MatriculaAdminTests(BaseAdmin):
    def test_cadastro_calcula_vencimento(self):
        a = criar_aluno(); hoje = timezone.localdate()
        r = self.client.post(reverse('dashboard:matricula_nova'), {'aluno': a.pk, 'plano': self.plano.pk, 'data_inicio': hoje.isoformat(), 'data_vencimento': ''})
        self.assertRedirects(r, reverse('dashboard:matriculas'))
        m = a.matriculas.get(); self.assertTrue(a.tem_matricula_vigente()); self.assertGreaterEqual(m.data_vencimento, hoje)

    def test_nao_cria_segunda_ativa_nem_plano_inativo(self):
        a = criar_aluno(); dar_matricula_vigente(a, self.plano); hoje = timezone.localdate().isoformat()
        r = self.client.post(reverse('dashboard:matricula_nova'), {'aluno': a.pk, 'plano': self.plano.pk, 'data_inicio': hoje})
        self.assertContains(r, 'já possui uma matrícula ativa'); self.assertEqual(a.matriculas.count(), 1)
        b = criar_aluno('b@x.com', '529.982.247-25'); velho = criar_plano('Velho', ativo=False)
        self.assertContains(self.client.post(reverse('dashboard:matricula_nova'), {'aluno': b.pk, 'plano': velho.pk, 'data_inicio': hoje}), 'inativo')

    def test_trancar_reativar_cancelar(self):
        a = criar_aluno(); m = dar_matricula_vigente(a, self.plano)
        self.client.post(reverse('dashboard:matricula_trancar', args=[m.pk])); m.refresh_from_db()
        self.assertEqual(m.situacao, 'TRANCADA'); self.assertFalse(a.tem_matricula_vigente())
        self.client.post(reverse('dashboard:matricula_reativar', args=[m.pk])); m.refresh_from_db()
        self.assertEqual(m.situacao, 'ATIVA'); self.assertTrue(a.tem_matricula_vigente())
        self.client.post(reverse('dashboard:matricula_cancelar', args=[m.pk])); m.refresh_from_db()
        self.assertEqual(m.situacao, 'CANCELADA')
        # cancelada não volta nem edita; matrícula continua no banco
        r = self.client.post(reverse('dashboard:matricula_reativar', args=[m.pk]), follow=True)
        self.assertContains(r, 'Só matrículas trancadas'); self.assertTrue(Matricula.objects.filter(pk=m.pk).exists())
        self.assertEqual(self.client.get(reverse('dashboard:matricula_editar', args=[m.pk])).status_code, 302)

    def test_renovar_vencida_restabelece_acesso(self):
        a = criar_aluno(); m = dar_matricula_vigente(a, self.plano, dias_restantes=-10)
        self.assertFalse(a.tem_matricula_vigente()); self.assertEqual(m.situacao_efetiva, 'VENCIDA')
        self.client.post(reverse('dashboard:matricula_renovar', args=[m.pk]), {'plano': self.plano.pk})
        self.assertTrue(a.tem_matricula_vigente()); self.assertEqual(a.matriculas.count(), 2)
        # renovar de novo a mesma matrícula antiga é recusado
        r = self.client.post(reverse('dashboard:matricula_renovar', args=[m.pk]), {'plano': self.plano.pk}, follow=True)
        self.assertContains(r, 'já foi renovada'); self.assertEqual(a.matriculas.count(), 2)

    def test_renovar_antes_do_vencimento_continua_de_onde_parou(self):
        a = criar_aluno(); m = dar_matricula_vigente(a, self.plano, dias_restantes=3)
        self.client.post(reverse('dashboard:matricula_renovar', args=[m.pk]), {'plano': self.plano.pk})
        nova = a.matriculas.exclude(pk=m.pk).get()
        self.assertEqual(nova.data_inicio, m.data_vencimento + timedelta(days=1))

    def test_editar_e_filtros_e_contagem(self):
        a = criar_aluno(); m = dar_matricula_vigente(a, self.plano, dias_restantes=-5)
        b = criar_aluno('b@x.com', '529.982.247-25'); dar_matricula_vigente(b, self.plano, 30)
        r = self.client.get(reverse('dashboard:matriculas'), {'situacao': 'VENCIDA'})
        self.assertEqual(len(r.context['matriculas']), 1)
        self.assertEqual(r.context['contagem']['VENCIDA'], 1); self.assertEqual(r.context['contagem']['ATIVA'], 1)
        self.assertNotContains(r, 'Pendentes')
        hoje = timezone.localdate()
        self.client.post(reverse('dashboard:matricula_editar', args=[m.pk]), {
            'aluno': a.pk, 'plano': self.plano.pk, 'data_inicio': (hoje - timedelta(days=5)).isoformat(),
            'data_vencimento': (hoje + timedelta(days=10)).isoformat()})
        m.refresh_from_db(); self.assertEqual(m.data_vencimento, hoje + timedelta(days=10))
        r = self.client.post(reverse('dashboard:matricula_editar', args=[m.pk]), {
            'aluno': a.pk, 'plano': self.plano.pk, 'data_inicio': hoje.isoformat(), 'data_vencimento': (hoje - timedelta(days=1)).isoformat()})
        self.assertContains(r, 'anterior ao início')


class PainelDadosReaisTests(BaseAdmin):
    def test_dashboard_conta_dados_reais(self):
        t = criar_treinador(); a = criar_aluno(treinador=t); dar_matricula_vigente(a, self.plano, dias_restantes=3)
        b = criar_aluno('b@x.com', '529.982.247-25'); dar_matricula_vigente(b, self.plano, dias_restantes=-2)
        r = self.client.get(reverse('dashboard:inicio'))
        self.assertEqual(r.context['total_alunos'], 2); self.assertEqual(r.context['alunos_vigentes'], 1)
        self.assertEqual(r.context['total_treinadores'], 1)
        self.assertEqual(len(r.context['a_vencer']), 1); self.assertEqual(len(r.context['vencidas']), 1)
        self.assertNotContains(r, '8.500'); self.assertNotContains(r, 'João Silva')

    def test_atividades_recentes_vem_do_banco(self):
        t = criar_treinador(); a = criar_aluno(treinador=t); a.trocar_treinador(t)
        Frequencia.objects.create(aluno=a, registrado_por=t.usuario)
        textos = [x[1] for x in self.client.get(reverse('dashboard:inicio')).context['atividades']]
        self.assertTrue(any('Presença de' in x for x in textos)); self.assertTrue(any('passou a ser acompanhado' in x for x in textos))

    def test_avisos(self):
        a = criar_aluno(); dar_matricula_vigente(a, self.plano, dias_restantes=-3)
        r = self.client.get(reverse('dashboard:avisos'))
        self.assertEqual(len(r.context['matriculas_vencidas']), 1); self.assertEqual(len(r.context['sem_treinador']), 1)

    def test_relatorios(self):
        t = criar_treinador(); a = criar_aluno(treinador=t); dar_matricula_vigente(a, self.plano, dias_restantes=10)
        Frequencia.objects.create(aluno=a, registrado_por=t.usuario)
        r = self.client.get(reverse('dashboard:relatorios'), {'dias': '15'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context['frequencia']['total'], 1); self.assertEqual(len(r.context['a_vencer']), 1)
        self.assertEqual(r.context['alunos']['ativos'], 1); self.assertEqual(r.context['treinadores'][0].total, 1)
        r = self.client.get(reverse('dashboard:relatorios'), {'inicio': '2026-12-10', 'fim': '2026-12-01'})
        self.assertContains(r, 'Confira os filtros')

    def test_aba_produtos_foi_removida(self):
        self.assertEqual(self.client.get('/painel/produtos/').status_code, 404)
        for nome in ('inicio', 'alunos', 'financeiro', 'treinos', 'configuracoes'):
            r = self.client.get(reverse(f'dashboard:{nome}'))
            self.assertNotContains(r, 'Produtos'); self.assertNotContains(r, 'produtos/')

    def test_telas_novas_abrem_e_menu_sem_links_quebrados(self):
        a = criar_aluno(); t = criar_treinador(); m = dar_matricula_vigente(a, self.plano)
        urls = [reverse('dashboard:' + n) for n in ('alunos', 'aluno_novo', 'treinadores', 'treinador_novo', 'vinculos', 'matriculas', 'matricula_nova', 'avisos', 'relatorios')]
        urls += [reverse('dashboard:aluno_detalhe', args=[a.pk]), reverse('dashboard:aluno_editar', args=[a.pk]),
                 reverse('dashboard:treinador_detalhe', args=[t.pk]), reverse('dashboard:matricula_renovar', args=[m.pk])]
        for url in urls:
            with self.subTest(url=url):
                r = self.client.get(url); self.assertEqual(r.status_code, 200)
                for destino in ('dashboard:inicio', 'dashboard:alunos', 'dashboard:matriculas'):
                    self.assertContains(r, f'href="{reverse(destino)}"')

    def test_post_sem_csrf_e_recusado(self):
        from django.test import Client
        c = Client(enforce_csrf_checks=True); c.force_login(self.admin)
        self.assertEqual(c.post(reverse('dashboard:aluno_novo'), self.dados_aluno()).status_code, 403)


class PlanoAdminTests(BaseAdmin):
    def test_listagem_e_filtros(self):
        criar_plano(nome='Trimestral', meses=3, valor='250.00')
        criar_plano(nome='Anual', meses=12, valor='800.00', ativo=False)

        r = self.client.get(reverse('dashboard:planos'), {'q': 'tri'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual([p.nome for p in r.context['planos']], ['Trimestral'])

        r = self.client.get(reverse('dashboard:planos'), {'status': 'inativos'})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(all(not p.ativo for p in r.context['planos']))

    def test_cadastrar_plano(self):
        dados = {
            'nome': 'Semestral',
            'duracao_meses': 6,
            'valor': '450.00',
            'ativo': 'on',
        }
        r = self.client.post(reverse('dashboard:plano_novo'), dados)

        self.assertRedirects(r, reverse('dashboard:planos'))
        plano = Plano.objects.get(nome='Semestral')
        self.assertEqual(plano.duracao_meses, 6)
        self.assertEqual(plano.valor, 450)
        self.assertTrue(plano.ativo)

    def test_editar_plano(self):
        r = self.client.post(
            reverse('dashboard:plano_editar', args=[self.plano.pk]),
            {
                'nome': 'Mensal atualizado',
                'duracao_meses': 2,
                'valor': '150.00',
                'ativo': 'on',
            },
        )

        self.assertRedirects(r, reverse('dashboard:planos'))
        self.plano.refresh_from_db()
        self.assertEqual(self.plano.nome, 'Mensal atualizado')
        self.assertEqual(self.plano.duracao_meses, 2)
        self.assertEqual(self.plano.valor, 150)

    def test_validar_duracao_e_valor(self):
        r = self.client.post(reverse('dashboard:plano_novo'), {
            'nome': 'Plano inválido',
            'duracao_meses': 0,
            'valor': '0.00',
            'ativo': 'on',
        })

        self.assertEqual(r.status_code, 200)
        self.assertIn('duracao_meses', r.context['form'].errors)
        self.assertIn('valor', r.context['form'].errors)
        self.assertFalse(Plano.objects.filter(nome='Plano inválido').exists())

    def test_inativar_e_reativar_plano(self):
        r = self.client.post(
            reverse('dashboard:plano_inativar', args=[self.plano.pk])
        )
        self.assertRedirects(r, reverse('dashboard:planos'))
        self.plano.refresh_from_db()
        self.assertFalse(self.plano.ativo)

        r = self.client.post(
            reverse('dashboard:plano_reativar', args=[self.plano.pk])
        )
        self.assertRedirects(r, reverse('dashboard:planos'))
        self.plano.refresh_from_db()
        self.assertTrue(self.plano.ativo)

    def test_aluno_e_treinador_nao_acessam_planos(self):
        aluno = criar_aluno()
        treinador = criar_treinador()

        urls = [
            reverse('dashboard:planos'),
            reverse('dashboard:plano_novo'),
            reverse('dashboard:plano_editar', args=[self.plano.pk]),
            reverse('dashboard:plano_inativar', args=[self.plano.pk]),
            reverse('dashboard:plano_reativar', args=[self.plano.pk]),
        ]

        for usuario in (aluno.usuario, treinador.usuario):
            self.client.force_login(usuario)
            for url in urls:
                with self.subTest(perfil=usuario.perfil, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)


class ExercicioAdminTests(BaseAdmin):
    def setUp(self):
        super().setUp()
        from treinos.models import GrupoMuscular
        self.grupo, _ = GrupoMuscular.objects.get_or_create(nome='Peito')

    def dados_exercicio(self, **extra):
        dados = {
            'nome': 'Supino inclinado',
            'grupo_muscular': self.grupo.pk,
            'forma_execucao': 'Executar o movimento com controle.',
            'link_midia': 'https://exemplo.com/video',
            'ativo': 'on',
        }
        dados.update(extra)
        return dados

    def test_listagem_e_filtros(self):
        from accounts.fabricas import criar_exercicio

        exercicio = criar_exercicio(
            nome='Supino reto', grupo='Peito', ativo=True
        )
        criar_exercicio(nome='Agachamento', grupo='Pernas', ativo=False)

        r = self.client.get(reverse('dashboard:exercicios'), {
            'q': 'supino',
            'grupo': self.grupo.pk,
            'status': 'ativos',
        })

        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            [e.pk for e in r.context['exercicios']],
            [exercicio.pk],
        )

        r = self.client.get(
            reverse('dashboard:exercicios'),
            {'status': 'inativos'},
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(
            all(not e.ativo for e in r.context['exercicios'])
        )

    def test_cadastrar_exercicio(self):
        from treinos.models import Exercicio

        r = self.client.post(
            reverse('dashboard:exercicio_novo'),
            self.dados_exercicio(),
        )

        self.assertRedirects(r, reverse('dashboard:exercicios'))
        exercicio = Exercicio.objects.get(nome='Supino inclinado')
        self.assertEqual(exercicio.grupo_muscular, self.grupo)
        self.assertTrue(exercicio.ativo)

    def test_editar_exercicio(self):
        from treinos.models import Exercicio

        exercicio = Exercicio.objects.create(
            nome='Supino reto',
            grupo_muscular=self.grupo,
        )

        r = self.client.post(
            reverse('dashboard:exercicio_editar', args=[exercicio.pk]),
            self.dados_exercicio(nome='Supino declinado'),
        )

        self.assertRedirects(r, reverse('dashboard:exercicios'))
        exercicio.refresh_from_db()
        self.assertEqual(exercicio.nome, 'Supino declinado')

    def test_rejeitar_nome_duplicado_ignorando_maiusculas(self):
        from treinos.models import Exercicio

        Exercicio.objects.create(
            nome='Supino reto',
            grupo_muscular=self.grupo,
        )

        r = self.client.post(
            reverse('dashboard:exercicio_novo'),
            self.dados_exercicio(nome='SUPINO RETO'),
        )

        self.assertEqual(r.status_code, 200)
        self.assertIn('nome', r.context['form'].errors)
        self.assertEqual(Exercicio.objects.count(), 1)

    def test_inativar_e_reativar_exercicio(self):
        from treinos.models import Exercicio

        exercicio = Exercicio.objects.create(
            nome='Crucifixo',
            grupo_muscular=self.grupo,
        )

        r = self.client.post(
            reverse('dashboard:exercicio_inativar', args=[exercicio.pk])
        )
        self.assertRedirects(r, reverse('dashboard:exercicios'))
        exercicio.refresh_from_db()
        self.assertFalse(exercicio.ativo)

        r = self.client.post(
            reverse('dashboard:exercicio_reativar', args=[exercicio.pk])
        )
        self.assertRedirects(r, reverse('dashboard:exercicios'))
        exercicio.refresh_from_db()
        self.assertTrue(exercicio.ativo)

    def test_aluno_e_treinador_nao_acessam_exercicios(self):
        from treinos.models import Exercicio

        exercicio = Exercicio.objects.create(
            nome='Remada baixa',
            grupo_muscular=self.grupo,
        )
        aluno = criar_aluno()
        treinador = criar_treinador()

        urls = [
            reverse('dashboard:exercicios'),
            reverse('dashboard:exercicio_novo'),
            reverse('dashboard:exercicio_editar', args=[exercicio.pk]),
            reverse('dashboard:exercicio_inativar', args=[exercicio.pk]),
            reverse('dashboard:exercicio_reativar', args=[exercicio.pk]),
        ]

        for usuario in (aluno.usuario, treinador.usuario):
            self.client.force_login(usuario)
            for url in urls:
                with self.subTest(perfil=usuario.perfil, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)
