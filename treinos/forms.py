"""Formulários da montagem de fichas de treino (RF08, RF09)."""

from django import forms
from django.core.exceptions import ValidationError
from django.forms import inlineformset_factory
from django.utils import timezone

from .models import DiaTreino, Exercicio, FichaTreino, GrupoMuscular, ItemTreino, validade_padrao


class FichaForm(forms.ModelForm):
    """Validade e observação da ficha. O início e a situação são definidos pelo sistema."""

    class Meta:
        model = FichaTreino
        fields = ['data_validade', 'observacao']
        widgets = {
            'data_validade': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'observacao': forms.Textarea(attrs={'rows': 3}),
        }
        labels = {'data_validade': 'Validade da ficha', 'observacao': 'Observações gerais'}

    def clean_data_validade(self):
        validade = self.cleaned_data['data_validade']
        inicio = self.instance.data_inicio if self.instance.pk else timezone.localdate()
        if hasattr(inicio, 'date'):
            inicio = inicio.date()
        if validade < inicio:
            raise ValidationError('A validade não pode ser anterior ao início da ficha.')
        return validade


class RenovarFichaForm(forms.Form):
    data_validade = forms.DateField(label='Validade da nova ficha',
                                    widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    observacao = forms.CharField(label='Observações gerais', required=False, widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, ficha, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial.setdefault('data_validade', validade_padrao())  # 45 dias, editável
        self.initial.setdefault('observacao', ficha.observacao)

    def clean_data_validade(self):
        validade = self.cleaned_data['data_validade']
        if validade <= timezone.localdate():
            raise ValidationError('A validade deve ser depois de hoje.')
        return validade


class DiaForm(forms.ModelForm):
    """Nome do treino e grupos musculares de um dia da semana."""

    class Meta:
        model = DiaTreino
        fields = ['nome_treino', 'grupos_musculares']
        widgets = {
            'nome_treino': forms.TextInput(attrs={'placeholder': 'Ex.: Treino A, Peito e Tríceps'}),
            'grupos_musculares': forms.CheckboxSelectMultiple,
        }
        labels = {'nome_treino': 'Nome do treino', 'grupos_musculares': 'Grupos musculares'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['grupos_musculares'].queryset = GrupoMuscular.objects.all()
        self.fields['grupos_musculares'].required = False


class ItemForm(forms.ModelForm):
    """Um exercício do catálogo dentro do dia, com séries, repetições, carga e descanso."""

    class Meta:
        model = ItemTreino
        fields = ['exercicio', 'ordem', 'series', 'repeticoes', 'carga_kg', 'descanso_s', 'observacao']
        widgets = {
            'ordem': forms.NumberInput(attrs={'min': 1, 'placeholder': 'auto'}),
            'series': forms.NumberInput(attrs={'min': 1}),
            'repeticoes': forms.TextInput(attrs={'placeholder': '12, 10-12...'}),
            'carga_kg': forms.NumberInput(attrs={'min': 0, 'step': '0.5'}),
            'descanso_s': forms.NumberInput(attrs={'min': 0, 'step': 5}),
        }
        labels = {'exercicio': 'Exercício', 'ordem': 'Ordem', 'series': 'Séries', 'repeticoes': 'Repetições',
                  'carga_kg': 'Carga (kg)', 'descanso_s': 'Descanso (s)', 'observacao': 'Observação'}

    def __init__(self, *args, exercicios=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['ordem'].required = False
        # Linhas novas começam sem valor: assim uma linha em branco é ignorada pelo formset.
        if not self.instance.pk:
            self.initial['ordem'] = None
        if exercicios is not None:
            self.fields['exercicio'].queryset = exercicios
        self.fields['exercicio'].label_from_instance = lambda e: f'{e.nome} ({e.grupo_muscular.nome})'

    def clean_series(self):
        series = self.cleaned_data['series']
        if series < 1:
            raise ValidationError('Informe ao menos 1 série.')
        return series

    def clean_repeticoes(self):
        repeticoes = self.cleaned_data['repeticoes'].strip()
        if not repeticoes:
            raise ValidationError('Informe as repetições.')
        return repeticoes


def fabricar_formset_itens(extra):
    return inlineformset_factory(DiaTreino, ItemTreino, form=ItemForm, extra=extra, can_delete=True)


def exercicios_disponiveis(ficha=None):
    """Catálogo para escolha: só exercícios ativos (RN09), mais os que a ficha em edição já usa."""
    consulta = Exercicio.objects.filter(ativo=True)
    if ficha is not None and ficha.pk:
        usados = Exercicio.objects.filter(itens__dia__ficha=ficha)
        consulta = Exercicio.objects.filter(pk__in=consulta.values('pk')) | usados
    return consulta.select_related('grupo_muscular').distinct().order_by('grupo_muscular__nome', 'nome')
