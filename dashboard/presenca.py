"""Registro administrativo de presença (RF20 e RN05)."""
from datetime import datetime

from django import forms
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts.models import Aluno, Usuario
from accounts.permissions import perfil_required
from frequencia.forms import DataPresencaForm
from frequencia.servicos import registrar_presencas


class PresencaAdminForm(DataPresencaForm):
    aluno = forms.ModelChoiceField(
        label='Aluno', queryset=Aluno.objects.none(),
        empty_label='Selecione um aluno')
    hora = forms.TimeField(label='Horário', widget=forms.TimeInput(
        attrs={'type': 'time'}, format='%H:%M'))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['aluno'].queryset = Aluno.objects.select_related('usuario').order_by(
            'usuario__first_name', 'usuario__last_name', 'pk')
        self.order_fields(['aluno', 'data', 'hora'])

    def clean(self):
        dados = super().clean()
        if dados.get('data') and dados.get('hora'):
            momento = timezone.make_aware(datetime.combine(dados['data'], dados['hora']))
            if momento > timezone.now():
                self.add_error('hora', 'Não é possível registrar presença no futuro.')
            else:
                dados['momento'] = momento
        return dados


@perfil_required(Usuario.Perfil.ADMIN)
@require_http_methods(['GET', 'POST'])
def registrar_frequencia(request):
    agora = timezone.localtime()
    form = PresencaAdminForm(
        request.POST if request.method == 'POST' else None,
        initial={'data': agora.date(), 'hora': agora.strftime('%H:%M')})
    if request.method == 'POST' and form.is_valid():
        aluno = form.cleaned_data['aluno']
        resultado = registrar_presencas(
            [aluno], form.cleaned_data['data'], request.user,
            momento=form.cleaned_data['momento'])
        if resultado.registrados:
            messages.success(request, f'Presença registrada para {aluno}.')
            return redirect('dashboard:frequencia')
        if resultado.ja_presentes:
            messages.warning(request, f'{aluno} já possui presença neste dia.')
        if resultado.sem_matricula:
            messages.error(request, f'{aluno} não possui matrícula vigente na data.')
    return render(request, 'dashboard/frequencia.html', {'form': form})
