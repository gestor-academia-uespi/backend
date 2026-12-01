from django import forms

from accounts.models import Aluno


class ContatoForm(forms.ModelForm):
    """O aluno só altera o próprio telefone (o resto é cadastro da academia)."""

    class Meta:
        model = Aluno
        fields = ['telefone']
        widgets = {'telefone': forms.TextInput(attrs={'placeholder': '(86) 90000-0000'})}
