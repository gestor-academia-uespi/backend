from datetime import date, timedelta

from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import ProtectedError
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from accounts.fabricas import criar_aluno, criar_treinador
from accounts.models import Aluno, Treinador, Usuario

from .models import DiaSemana, DiaTreino, Exercicio, FichaTreino, GrupoMuscular


class GrupoMuscularTests(TestCase):
    """Regras do novo model de grupos musculares."""

    def test_nome_do_grupo_e_unico(self):
        GrupoMuscular.objects.create(nome='Peito')
        with self.assertRaises(IntegrityError), transaction.atomic():
            GrupoMuscular.objects.create(nome='Peito')

    def test_str_do_exercicio_mostra_o_grupo(self):
        peito = GrupoMuscular.objects.create(nome='Peito')
        exercicio = Exercicio.objects.create(nome='Supino reto', grupo_muscular=peito)
        self.assertEqual(str(exercicio), 'Supino reto (Peito)')

    def test_grupo_em_uso_nao_pode_ser_apagado(self):
        peito = GrupoMuscular.objects.create(nome='Peito')
        Exercicio.objects.create(nome='Supino reto', grupo_muscular=peito)
        with self.assertRaises(ProtectedError):
            peito.delete()

    def test_dia_de_treino_aceita_varios_grupos_e_grupo_serve_a_varios_dias(self):
        peito = GrupoMuscular.objects.create(nome='Peito')
        triceps = GrupoMuscular.objects.create(nome='Tríceps')

        usuario_t = Usuario.objects.create_user(
            email='t@teste.com', password='senha-de-teste-123', perfil=Usuario.Perfil.TREINADOR)
        treinador = Treinador.objects.create(usuario=usuario_t, cref='000001-G/PI')
        usuario_a = Usuario.objects.create_user(
            email='a@teste.com', password='senha-de-teste-123', perfil=Usuario.Perfil.ALUNO)
        aluno = Aluno.objects.create(
            usuario=usuario_a, treinador=treinador, cpf='111.111.111-11',
            data_nascimento=date(2000, 1, 1))
        ficha = FichaTreino.objects.create(aluno=aluno, treinador=treinador)

        segunda = DiaTreino.objects.create(
            ficha=ficha, dia_semana=DiaSemana.SEGUNDA, nome_treino='Treino A')
        sexta = DiaTreino.objects.create(
            ficha=ficha, dia_semana=DiaSemana.SEXTA, nome_treino='Treino C')
        segunda.grupos_musculares.set([peito, triceps])
        sexta.grupos_musculares.set([peito])

        self.assertEqual(
            set(segunda.grupos_musculares.values_list('nome', flat=True)), {'Peito', 'Tríceps'})
        self.assertEqual(peito.dias.count(), 2)  # o mesmo grupo em dois dias
        self.assertEqual(triceps.dias.count(), 1)


class MigracaoGruposMuscularesTests(TransactionTestCase):
    """Garante que a troca do texto pelo model GrupoMuscular preserva os exercícios.

    Volta o banco de teste ao estado ANTIGO (migration 0002, texto ainda presente), cadastra
    exercícios com grafias bagunçadas e roda as migrations 0003 e 0004.
    """

    ANTES = [('treinos', '0002_grupomuscular_e_relacoes')]
    DEPOIS = [('treinos', '0004_grupo_muscular_obrigatorio')]

    def setUp(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.ANTES)
        apps_antigo = executor.loader.project_state(self.ANTES).apps
        Exercicio = apps_antigo.get_model('treinos', 'Exercicio')
        for nome, grupo in [
            ('Supino reto', 'Peito'),
            ('Supino inclinado', 'peito '),
            ('Crucifixo', '  PEITO'),
            ('Remada curvada', 'Costas'),
            ('Agachamento', 'Pernas   e  Glúteos'),
            ('Exercício sem grupo', ''),
        ]:
            Exercicio.objects.create(nome=nome, grupo_muscular=grupo)

    def tearDown(self):
        # Deixa o banco de teste na versão mais nova, para não afetar outros testes.
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_exercicios_sao_preservados_e_grupos_unificados(self):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(self.DEPOIS)
        apps_novo = executor.loader.project_state(self.DEPOIS).apps
        Exercicio = apps_novo.get_model('treinos', 'Exercicio')
        GrupoMuscular = apps_novo.get_model('treinos', 'GrupoMuscular')

        # Nenhum exercício se perdeu e cada um continua com o mesmo nome...
        self.assertEqual(Exercicio.objects.count(), 6)
        grupo_de = {
            e.nome: e.grupo_muscular.nome
            for e in Exercicio.objects.select_related('grupo_muscular')
        }
        # ...ligado ao grupo certo; as três grafias de "peito" viraram um só grupo (a primeira).
        self.assertEqual(grupo_de, {
            'Supino reto': 'Peito',
            'Supino inclinado': 'Peito',
            'Crucifixo': 'Peito',
            'Remada curvada': 'Costas',
            'Agachamento': 'Pernas e Glúteos',
            'Exercício sem grupo': 'Não informado',
        })
        self.assertEqual(
            set(GrupoMuscular.objects.values_list('nome', flat=True)),
            {'Peito', 'Costas', 'Pernas e Glúteos', 'Não informado'},
        )


class FichaTreinoRegrasTests(TestCase):
    """Validade da ficha (RF06/RF13) e a regra de uma única ficha ativa por aluno (RN08)."""

    def setUp(self):
        self.treinador = criar_treinador()
        self.aluno = criar_aluno(treinador=self.treinador)

    def test_dias_para_vencer_e_vencida(self):
        hoje = timezone.localdate()
        ficha = FichaTreino.objects.create(
            aluno=self.aluno, treinador=self.treinador, data_validade=hoje + timedelta(days=7))
        self.assertEqual(ficha.dias_para_vencer(), 7)
        self.assertFalse(ficha.esta_vencida())
        ficha.data_validade = hoje  # no próprio dia da validade ainda vale
        self.assertEqual(ficha.dias_para_vencer(), 0)
        self.assertFalse(ficha.esta_vencida())
        ficha.data_validade = hoje - timedelta(days=1)
        self.assertEqual(ficha.dias_para_vencer(), -1)
        self.assertTrue(ficha.esta_vencida())

    def test_somente_uma_ficha_ativa_por_aluno(self):
        FichaTreino.objects.create(aluno=self.aluno, treinador=self.treinador)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FichaTreino.objects.create(aluno=self.aluno, treinador=self.treinador)

    def test_fichas_historicas_podem_ser_varias(self):
        for _ in range(2):
            FichaTreino.objects.create(
                aluno=self.aluno, treinador=self.treinador, situacao=FichaTreino.Situacao.HISTORICO)
        FichaTreino.objects.create(aluno=self.aluno, treinador=self.treinador)
        self.assertEqual(FichaTreino.objects.filter(aluno=self.aluno).count(), 3)
