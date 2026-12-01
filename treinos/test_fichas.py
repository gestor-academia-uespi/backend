from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.fabricas import criar_aluno, criar_exercicio, criar_treinador
from treinos.models import DiaTreino, FichaTreino, ItemTreino
from treinos.servicos import renovar_ficha


def post_ficha(validade, dias, exercicios=None):
    """Monta o POST do formulário. dias: {numero: (nome, [(exercicio_pk, series, reps), ...])}."""
    d = {'ficha-data_validade': validade.isoformat(), 'ficha-observacao': 'obs'}
    for n in range(7):
        d[f'itens{n}-TOTAL_FORMS'] = '0'; d[f'itens{n}-INITIAL_FORMS'] = '0'
        d[f'itens{n}-MIN_NUM_FORMS'] = '0'; d[f'itens{n}-MAX_NUM_FORMS'] = '1000'
        d[f'dia{n}-nome_treino'] = ''
    for n, (nome, itens) in dias.items():
        d[f'dia{n}-ativo'] = 'on'; d[f'dia{n}-nome_treino'] = nome
        d[f'itens{n}-TOTAL_FORMS'] = str(len(itens))
        for i, (ex, series, reps) in enumerate(itens):
            d[f'itens{n}-{i}-exercicio'] = str(ex); d[f'itens{n}-{i}-series'] = str(series)
            d[f'itens{n}-{i}-repeticoes'] = reps; d[f'itens{n}-{i}-ordem'] = ''
            d[f'itens{n}-{i}-carga_kg'] = '20'; d[f'itens{n}-{i}-descanso_s'] = '60'; d[f'itens{n}-{i}-observacao'] = ''
    return d


class FichaBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t1 = criar_treinador()
        cls.t2 = criar_treinador('t2@x.com', '000002-G/PI')
        cls.aluno = criar_aluno(treinador=cls.t1)
        cls.outro = criar_aluno('o@x.com', '529.982.247-25', treinador=cls.t2)
        cls.supino = criar_exercicio('Supino reto', 'Peito')
        cls.agacho = criar_exercicio('Agachamento', 'Pernas')
        cls.hoje = timezone.localdate()

    def setUp(self):
        self.client.force_login(self.t1.usuario)

    def criar(self, aluno=None, treinador=None, validade=45):
        f = FichaTreino.objects.create(aluno=aluno or self.aluno, treinador=treinador or self.t1,
                                       data_validade=self.hoje + timedelta(days=validade))
        dia = DiaTreino.objects.create(ficha=f, dia_semana=0, nome_treino='Treino A')
        ItemTreino.objects.create(dia=dia, exercicio=self.supino, ordem=1, series=3, repeticoes='10')
        return f


class CriarFichaTests(FichaBase):
    def test_criar_ficha_completa(self):
        url = reverse('treinos:nova', args=[self.aluno.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        dados = post_ficha(self.hoje + timedelta(days=45), {
            0: ('Treino A', [(self.supino.pk, 4, '8-10'), (self.agacho.pk, 3, 'até a falha')]),
            2: ('Treino B', [(self.agacho.pk, 3, '12')])})
        r = self.client.post(url, dados)
        f = FichaTreino.objects.get(aluno=self.aluno)
        self.assertRedirects(r, reverse('treinos:detalhe', args=[f.pk]))
        self.assertEqual(f.situacao, 'ATIVA'); self.assertEqual(f.treinador, self.t1)
        self.assertEqual(f.dias.count(), 2)
        itens = list(f.dias.get(dia_semana=0).itens.all())
        self.assertEqual([i.ordem for i in itens], [1, 2]); self.assertEqual(itens[1].repeticoes, 'até a falha')
        self.assertContains(self.client.get(reverse('treinos:detalhe', args=[f.pk])), 'Supino reto')

    def test_validacoes(self):
        url = reverse('treinos:nova', args=[self.aluno.pk]); v = self.hoje + timedelta(days=30)
        self.assertContains(self.client.post(url, post_ficha(v, {})), 'Marque ao menos um dia')
        self.assertContains(self.client.post(url, post_ficha(v, {0: ('A', [])})), 'ao menos um exercício')
        self.assertContains(self.client.post(url, post_ficha(v, {0: ('A', [(self.supino.pk, 0, '10')])})), 'ao menos 1 série')
        self.assertContains(self.client.post(url, post_ficha(self.hoje - timedelta(days=1), {0: ('A', [(self.supino.pk, 3, '10')])})), 'anterior ao início')
        self.assertFalse(FichaTreino.objects.exists())

    def test_so_exercicios_ativos(self):
        velho = criar_exercicio('Antigo', 'Peito', ativo=False)
        url = reverse('treinos:nova', args=[self.aluno.pk])
        self.assertNotContains(self.client.get(url), 'Antigo')
        r = self.client.post(url, post_ficha(self.hoje + timedelta(days=30), {0: ('A', [(velho.pk, 3, '10')])}))
        self.assertEqual(r.status_code, 200); self.assertFalse(FichaTreino.objects.exists())

    def test_nova_ficha_manda_a_anterior_para_o_historico(self):
        antiga = self.criar()
        self.client.post(reverse('treinos:nova', args=[self.aluno.pk]),
                         post_ficha(self.hoje + timedelta(days=45), {1: ('B', [(self.supino.pk, 3, '10')])}))
        antiga.refresh_from_db()
        self.assertEqual(antiga.situacao, 'HISTORICO')
        self.assertEqual(FichaTreino.objects.filter(aluno=self.aluno, situacao='ATIVA').count(), 1)

    def test_nao_cria_ficha_para_aluno_de_outro_treinador(self):
        url = reverse('treinos:nova', args=[self.outro.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        r = self.client.post(url, post_ficha(self.hoje + timedelta(days=30), {0: ('A', [(self.supino.pk, 3, '10')])}))
        self.assertEqual(r.status_code, 404); self.assertFalse(FichaTreino.objects.filter(aluno=self.outro).exists())


class EditarFichaTests(FichaBase):
    def test_editar_ajusta_carga_remove_dia_e_adiciona_exercicio(self):
        f = self.criar(); dia = f.dias.get(); item = dia.itens.get()
        d = post_ficha(self.hoje + timedelta(days=45), {0: ('Treino A', [(self.supino.pk, 3, '10')])})
        d.update({'itens0-TOTAL_FORMS': '2', 'itens0-INITIAL_FORMS': '1', 'itens0-0-id': str(item.pk), 'itens0-0-dia': str(dia.pk),
                  'itens0-0-carga_kg': '55', 'itens0-1-exercicio': str(self.agacho.pk), 'itens0-1-series': '4',
                  'itens0-1-repeticoes': '12', 'itens0-1-ordem': '', 'itens0-1-carga_kg': '', 'itens0-1-descanso_s': '', 'itens0-1-observacao': ''})
        self.assertRedirects(self.client.post(reverse('treinos:editar', args=[f.pk]), d), reverse('treinos:detalhe', args=[f.pk]))
        item.refresh_from_db(); self.assertEqual(float(item.carga_kg), 55)
        self.assertEqual(dia.itens.count(), 2)
        # desmarcar o dia o remove
        d2 = post_ficha(self.hoje + timedelta(days=45), {3: ('Novo', [(self.supino.pk, 3, '10')])})
        self.client.post(reverse('treinos:editar', args=[f.pk]), d2)
        self.assertEqual(list(f.dias.values_list('dia_semana', flat=True)), [3])

    def test_nao_edita_ficha_de_aluno_de_outro_treinador(self):
        f = self.criar(self.outro, self.t2)
        for nome in ('detalhe', 'editar', 'renovar'):
            self.assertEqual(self.client.get(reverse(f'treinos:{nome}', args=[f.pk])).status_code, 404)
        r = self.client.post(reverse('treinos:editar', args=[f.pk]), post_ficha(self.hoje + timedelta(days=9), {0: ('X', [(self.supino.pk, 1, '1')])}))
        self.assertEqual(r.status_code, 404)

    def test_troca_de_treinador_transfere_a_edicao(self):
        f = self.criar(); self.aluno.trocar_treinador(self.t2)
        self.assertEqual(self.client.get(reverse('treinos:editar', args=[f.pk])).status_code, 404)  # t1 perdeu o acesso
        self.client.force_login(self.t2.usuario)
        self.assertEqual(self.client.get(reverse('treinos:editar', args=[f.pk])).status_code, 200)  # t2 edita, apesar de f.treinador ser t1

    def test_historico_so_consulta(self):
        f = self.criar(); f.situacao = 'HISTORICO'; f.save()
        self.assertEqual(self.client.get(reverse('treinos:detalhe', args=[f.pk])).status_code, 200)
        self.assertRedirects(self.client.get(reverse('treinos:editar', args=[f.pk])), reverse('treinos:detalhe', args=[f.pk]))
        self.assertRedirects(self.client.get(reverse('treinos:renovar', args=[f.pk])), reverse('treinos:detalhe', args=[f.pk]))


class RenovarFichaTests(FichaBase):
    def test_renovar_copia_e_arquiva_a_anterior(self):
        f = self.criar(validade=-2)
        self.assertContains(self.client.get(reverse('treinos:renovar', args=[f.pk])), (self.hoje + timedelta(days=45)).isoformat())
        r = self.client.post(reverse('treinos:renovar', args=[f.pk]), {'data_validade': (self.hoje + timedelta(days=45)).isoformat(), 'observacao': ''})
        f.refresh_from_db(); self.assertEqual(f.situacao, 'HISTORICO')
        nova = FichaTreino.objects.get(aluno=self.aluno, situacao='ATIVA')
        self.assertRedirects(r, reverse('treinos:editar', args=[nova.pk]))
        self.assertEqual(nova.data_validade, self.hoje + timedelta(days=45))
        self.assertEqual(nova.dias.get().itens.get().exercicio, self.supino)
        self.assertTrue(f.dias.exists())  # a antiga continua consultável

    def test_validade_personalizada_e_invalida(self):
        f = self.criar()
        r = self.client.post(reverse('treinos:renovar', args=[f.pk]), {'data_validade': self.hoje.isoformat(), 'observacao': ''})
        self.assertContains(r, 'depois de hoje'); f.refresh_from_db(); self.assertEqual(f.situacao, 'ATIVA')
        self.client.post(reverse('treinos:renovar', args=[f.pk]), {'data_validade': (self.hoje + timedelta(days=60)).isoformat(), 'observacao': ''})
        self.assertEqual(FichaTreino.objects.get(situacao='ATIVA').data_validade, self.hoje + timedelta(days=60))

    def test_atomicidade_se_falhar_a_ficha_anterior_continua_ativa(self):
        from unittest import mock
        f = self.criar()
        with mock.patch('treinos.servicos.ItemTreino.objects.bulk_create', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                renovar_ficha(f, self.t1, self.hoje + timedelta(days=45))
        f.refresh_from_db(); self.assertEqual(f.situacao, 'ATIVA'); self.assertEqual(FichaTreino.objects.count(), 1)

    def test_exercicio_inativo_nao_e_copiado(self):
        f = self.criar(); self.supino.ativo = False; self.supino.save()
        nova, ignorados = renovar_ficha(f, self.t1, self.hoje + timedelta(days=45))
        self.assertEqual(ignorados, 1); self.assertEqual(ItemTreino.objects.filter(dia__ficha=nova).count(), 0)


class ListaTests(FichaBase):
    def test_lista_so_dos_meus_alunos(self):
        self.criar()
        r = self.client.get(reverse('treinos:lista'))
        self.assertContains(r, 'Em dia'); self.assertNotContains(r, 'o@x.com')
        self.assertEqual(len(r.context['alunos']), 1)
