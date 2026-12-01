from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.fabricas import criar_aluno, criar_exercicio, criar_plano, criar_treinador, dar_matricula_vigente
from frequencia.models import Frequencia
from planos.models import Matricula
from treinos.models import DiaTreino, FichaTreino, ItemTreino

ROTAS = ['area_aluno:inicio', 'area_aluno:ficha', 'area_aluno:historico', 'area_aluno:dados']


class AreaAlunoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = criar_treinador(); cls.hoje = timezone.localdate()
        cls.aluno = criar_aluno(treinador=cls.t); cls.aluno.usuario.first_name = 'Ana'; cls.aluno.usuario.save()
        cls.outro = criar_aluno('o@x.com', '529.982.247-25', cls.t)
        cls.plano = criar_plano()
        dar_matricula_vigente(cls.aluno, cls.plano); dar_matricula_vigente(cls.outro, cls.plano)
        cls.supino = criar_exercicio('Supino reto', 'Peito')

    def ficha(self, aluno=None, validade=30, dia=None, situacao='ATIVA'):
        f = FichaTreino.objects.create(aluno=aluno or self.aluno, treinador=self.t, situacao=situacao,
                                       data_validade=self.hoje + timedelta(days=validade))
        d = DiaTreino.objects.create(ficha=f, dia_semana=self.hoje.weekday() if dia is None else dia, nome_treino='Treino do dia')
        ItemTreino.objects.create(dia=d, exercicio=self.supino, series=4, repeticoes='8-10', carga_kg='40', descanso_s=90, observacao='Controle a descida')
        return f

    def setUp(self):
        self.client.force_login(self.aluno.usuario)

    def test_treino_do_dia(self):
        self.ficha()
        r = self.client.get(reverse('area_aluno:inicio'))
        for texto in ('Treino do dia', 'Supino reto', '4 x 8-10', '40 kg', '90 s', 'Controle a descida', 'Ana'):
            self.assertContains(r, texto)

    def test_dia_de_descanso_e_sem_ficha(self):
        self.assertContains(self.client.get(reverse('area_aluno:inicio')), 'Sua ficha ainda não foi montada')
        self.ficha(dia=(self.hoje.weekday() + 1) % 7)
        self.assertContains(self.client.get(reverse('area_aluno:inicio')), 'Dia de descanso')

    def test_outros_dias_na_ficha(self):
        self.ficha(dia=2)
        r = self.client.get(reverse('area_aluno:ficha'), {'dia': 2}); self.assertContains(r, 'Treino do dia')
        self.assertContains(self.client.get(reverse('area_aluno:ficha'), {'dia': 'x'}), 'Minha ficha')  # parâmetro inválido não quebra
        self.assertContains(self.client.get(reverse('area_aluno:ficha'), {'dia': 99}), 'Minha ficha')

    def test_avisos_de_ficha_e_matricula(self):
        self.ficha(validade=5)
        self.assertContains(self.client.get(reverse('area_aluno:inicio')), 'Sua ficha vence em 5 dia')
        FichaTreino.objects.all().delete(); self.ficha(validade=-2)
        r = self.client.get(reverse('area_aluno:inicio'))
        self.assertContains(r, 'Sua ficha está vencida'); self.assertContains(r, 'Supino reto')  # continua vendo o treino
        Matricula.objects.filter(aluno=self.aluno).update(data_vencimento=self.hoje + timedelta(days=4))
        self.assertContains(self.client.get(reverse('area_aluno:inicio')), 'Sua matrícula vence em 4 dia')

    def test_historico_de_frequencia_e_fichas(self):
        antiga = self.ficha(situacao='HISTORICO')
        Frequencia.objects.create(aluno=self.aluno, registrado_por=self.t.usuario)
        Frequencia.objects.create(aluno=self.outro, registrado_por=self.t.usuario)
        r = self.client.get(reverse('area_aluno:historico'))
        self.assertEqual(r.context['total'], 1); self.assertEqual(len(r.context['fichas_anteriores']), 1)
        self.assertContains(self.client.get(reverse('area_aluno:ficha_anterior', args=[antiga.pk])), 'Supino reto')
        self.assertContains(self.client.get(reverse('area_aluno:historico'), {'inicio': 'lixo'}), 'Data inválida')

    def test_nao_ve_ficha_de_outro_aluno(self):
        alheia = self.ficha(aluno=self.outro, situacao='HISTORICO')
        self.assertEqual(self.client.get(reverse('area_aluno:ficha_anterior', args=[alheia.pk])).status_code, 404)

    def test_aluno_nao_edita_ficha_nem_acessa_area_do_treinador(self):
        f = self.ficha()
        for url in (reverse('treinos:editar', args=[f.pk]), reverse('treinos:renovar', args=[f.pk]), reverse('frequencia:registrar')):
            self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(reverse('treinos:editar', args=[f.pk]), {}).status_code, 403)

    def test_aluno_edita_so_o_telefone(self):
        self.client.post(reverse('area_aluno:dados'), {'telefone': '(86) 98888-7777', 'cpf': '000', 'treinador': ''})
        self.aluno.refresh_from_db()
        self.assertEqual(self.aluno.telefone, '(86) 98888-7777'); self.assertEqual(self.aluno.cpf, '111.111.111-11'); self.assertEqual(self.aluno.treinador, self.t)


class BloqueioRN01Tests(TestCase):
    """Sem matrícula vigente: nenhuma tela do aluno abre, nem digitando a URL direto."""

    def setUp(self):
        self.aluno = criar_aluno(); self.plano = criar_plano(); self.client.force_login(self.aluno.usuario)
        self.hoje = timezone.localdate()

    def matricular(self, **extra):
        base = dict(aluno=self.aluno, plano=self.plano, data_inicio=self.hoje - timedelta(days=50), data_vencimento=self.hoje - timedelta(days=5))
        base.update(extra); return Matricula.objects.create(**base)

    def checar_bloqueio(self, texto):
        ficha = FichaTreino.objects.create(aluno=self.aluno, treinador=criar_treinador(), data_validade=self.hoje + timedelta(days=9))
        for nome in ROTAS + ['area_aluno:ficha_anterior']:
            with self.subTest(rota=nome):
                url = reverse(nome, args=[ficha.pk]) if nome.endswith('anterior') else reverse(nome)
                self.assertRedirects(self.client.get(url), reverse('area_aluno:bloqueado'), fetch_redirect_response=False)
        r = self.client.get(reverse('area_aluno:bloqueado'))
        self.assertContains(r, texto); self.assertContains(r, 'recepção')
        self.assertNotContains(r, 'Minha ficha')  # sem menu nem dados

    def test_vencida(self):
        self.matricular(); self.checar_bloqueio('venceu em')

    def test_trancada(self):
        self.matricular(situacao='TRANCADA', data_vencimento=self.hoje + timedelta(days=9)); self.checar_bloqueio('trancada')

    def test_cancelada(self):
        self.matricular(situacao='CANCELADA', data_vencimento=self.hoje + timedelta(days=9)); self.checar_bloqueio('cancelada')

    def test_sem_matricula(self):
        self.checar_bloqueio('ainda não possui matrícula')

    def test_renovar_restabelece_o_acesso(self):
        m = self.matricular(); self.assertEqual(self.client.get(reverse('area_aluno:inicio')).status_code, 302)
        from planos.servicos import renovar_matricula
        renovar_matricula(m)
        self.assertEqual(self.client.get(reverse('area_aluno:inicio')).status_code, 200)
        self.assertRedirects(self.client.get(reverse('area_aluno:bloqueado')), reverse('area_aluno:inicio'), fetch_redirect_response=False)
