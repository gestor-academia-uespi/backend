from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from accounts.models import Aluno

DATA = forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')


class DataPresencaForm(forms.Form):
    data = forms.DateField(label='Data', widget=DATA)

    def clean_data(self):
        data = self.cleaned_data['data']
        if data > timezone.localdate():
            raise ValidationError('Não é possível registrar presença em data futura.')
        return data


class FiltroHistoricoForm(forms.Form):
    aluno = forms.ModelChoiceField(label='Aluno', queryset=Aluno.objects.none(), required=False,
                                   empty_label='Todos os meus alunos')
    inicio = forms.DateField(label='De', widget=DATA, required=False)
    fim = forms.DateField(label='Até', widget=DATA, required=False)

    def __init__(self, *args, alunos, **kwargs):
        super().__init__(*args, **kwargs)
        # O filtro só aceita alunos do próprio treinador: outro id vira erro de validação.
        self.fields['aluno'].queryset = alunos
        self.fields['aluno'].label_from_instance = lambda a: str(a)

    def clean(self):
        dados = super().clean()
        if dados.get('inicio') and dados.get('fim') and dados['inicio'] > dados['fim']:
            raise ValidationError('A data inicial não pode ser depois da final.')
        return dados
