"""RNF05: o treino do dia deve carregar em até 2 s (tempo do servidor, ficha grande)."""

from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.fabricas import criar_aluno, criar_exercicio, criar_plano, criar_treinador, dar_matricula_vigente
from treinos.models import DiaTreino, FichaTreino, ItemTreino

from .desempenho import LIMITE_SEGUNDOS, medir_treino_do_dia


class TreinoDoDiaDesempenhoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        hoje = timezone.localdate()
        treinador = criar_treinador()
        cls.aluno = criar_aluno(treinador=treinador)
        dar_matricula_vigente(cls.aluno, criar_plano())
        exercicios = [criar_exercicio(f'Exercício {i}', 'Peito' if i % 2 else 'Costas') for i in range(10)]
        ficha = FichaTreino.objects.create(aluno=cls.aluno, treinador=treinador, situacao='ATIVA',
                                           data_validade=hoje + timedelta(days=30))
        # Ficha grande de propósito: 7 dias com 10 exercícios cada (70 itens), mais que o normal.
        for dia in range(7):
            d = DiaTreino.objects.create(ficha=ficha, dia_semana=dia, nome_treino=f'Treino {dia}')
            for ordem, ex in enumerate(exercicios):
                ItemTreino.objects.create(dia=d, exercicio=ex, ordem=ordem, series=4, repeticoes='10-12',
                                          carga_kg='30', descanso_s=60)

    def test_treino_do_dia_responde_em_ate_2_segundos(self):
        self.client.force_login(self.aluno.usuario)
        r = medir_treino_do_dia(self.client, repeticoes=20)
        print(f"\nRNF05: média {r['media']*1000:.0f} ms, p95 {r['p95']*1000:.0f} ms, "
              f"máx {r['maximo']*1000:.0f} ms, página {r['tamanho_kb']:.1f} KB")
        self.assertLessEqual(r['p95'], LIMITE_SEGUNDOS)
        self.assertLess(r['tamanho_kb'], 500)  # página leve para a conexão 4G

    def test_comando_de_medicao_falha_sem_aluno(self):
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):
            call_command('medir_treino_do_dia', email='nao-existe@x.com')
