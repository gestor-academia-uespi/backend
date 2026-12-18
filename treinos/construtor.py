"""Montagem da ficha de treino: um formulário por dia da semana, cada um com seus exercícios.

A tela tem 7 blocos (segunda a domingo). Cada bloco tem um checkbox "treina neste dia", um DiaForm
(nome do treino e grupos) e um formset de ItemForm (os exercícios). Esta classe cria os formulários,
valida tudo junto e grava dentro de transaction.atomic(). A view só chama construir/validar/salvar.
"""

from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

from .forms import DiaForm, FichaForm, exercicios_disponiveis, fabricar_formset_itens
from .models import DiaSemana, DiaTreino, FichaTreino


@dataclass
class BlocoDia:
    numero: int
    rotulo: str
    ativo: bool
    form: DiaForm
    formset: object
    erro: str = ''


class ConstrutorFicha:
    def __init__(self, aluno, treinador, ficha=None, dados=None):
        """ficha=None cria uma ficha nova; com ficha, edita a ficha ativa existente."""
        self.aluno, self.treinador, self.ficha, self.dados = aluno, treinador, ficha, dados
        self.erro_geral = ''
        self.ficha_form = FichaForm(dados, instance=ficha, prefix='ficha')
        exercicios = exercicios_disponiveis(ficha)

        existentes = {}
        if ficha is not None:
            existentes = {d.dia_semana: d for d in ficha.dias.prefetch_related('grupos_musculares')}

        self.blocos = []
        for numero, rotulo in DiaSemana.choices:
            existente = existentes.get(numero)
            if dados is not None:
                ativo = dados.get(f'dia{numero}-ativo') == 'on'
            else:
                ativo = existente is not None
            extra = 1 if existente is None or not existente.itens.exists() else 0
            Formset = fabricar_formset_itens(extra)
            self.blocos.append(BlocoDia(
                numero=numero, rotulo=rotulo, ativo=ativo,
                form=DiaForm(dados, instance=existente, prefix=f'dia{numero}'),
                formset=Formset(dados, instance=existente or DiaTreino(), prefix=f'itens{numero}',
                                form_kwargs={'exercicios': exercicios}),
            ))

    # ---------------------------------------------------------------- validação
    def is_valid(self):
        valido = self.ficha_form.is_valid()
        algum_dia = False
        for bloco in self.blocos:
            if not bloco.ativo:
                continue
            algum_dia = True
            dia_ok = bloco.form.is_valid()
            itens_ok = bloco.formset.is_valid()
            valido = valido and dia_ok and itens_ok
            if dia_ok and itens_ok and not self._itens_validos(bloco):
                bloco.erro = 'Adicione ao menos um exercício a este dia (ou desmarque o dia).'
                valido = False
        if not algum_dia:
            self.erro_geral = 'Marque ao menos um dia da semana e monte o treino.'
            valido = False
        return valido

    @staticmethod
    def _itens_validos(bloco):
        """Linhas preenchidas e não marcadas para remover (linhas em branco são ignoradas)."""
        return [f for f in bloco.formset.forms if f.cleaned_data and not f.cleaned_data.get('DELETE')]

    # ---------------------------------------------------------------- gravação
    @transaction.atomic
    def salvar(self):
        """Grava a ficha e seus dias/exercícios. Em ficha nova, a ativa anterior vai para o histórico (RN08)."""
        if self.ficha is None:
            # Uma a uma (e não com .update()) para a mudança ATIVA -> HISTORICO entrar na auditoria.
            for anterior in FichaTreino.objects.filter(aluno=self.aluno, situacao=FichaTreino.Situacao.ATIVA):
                anterior.situacao = FichaTreino.Situacao.HISTORICO
                anterior.save(update_fields=['situacao'])
            ficha = self.ficha_form.save(commit=False)
            ficha.aluno, ficha.treinador = self.aluno, self.treinador
            ficha.data_inicio = timezone.localdate()
            ficha.situacao = FichaTreino.Situacao.ATIVA
            ficha.save()
        else:
            ficha = self.ficha_form.save()

        for bloco in self.blocos:
            existente = bloco.form.instance if bloco.form.instance.pk else None
            if not bloco.ativo:
                if existente is not None:
                    existente.delete()  # o model apaga os exercícios do dia em cascata
                continue
            dia = bloco.form.save(commit=False)
            dia.ficha, dia.dia_semana = ficha, bloco.numero
            dia.save()
            bloco.form.save_m2m()

            bloco.formset.instance = dia
            # Numera os exercícios em sequência (1, 2, 3...), respeitando a ordem que o treinador digitou.
            for posicao, form in enumerate(sorted(
                    self._itens_validos(bloco),
                    key=lambda f: (f.cleaned_data.get('ordem') or 10**6, f.prefix)), start=1):
                form.instance.ordem = posicao
            bloco.formset.save()
        self.ficha = ficha
        return ficha
