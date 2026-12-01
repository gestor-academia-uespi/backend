"""Frequência na área do treinador (RF11, RF12): só alunos vinculados a ele."""

from datetime import timedelta

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts.escopo import alunos_do_treinador, treinador_do_usuario
from accounts.models import Usuario
from accounts.permissions import perfil_required
from planos.servicos import matricula_cobre_data

from .forms import DataPresencaForm, FiltroHistoricoForm
from .models import Frequencia
from .servicos import registrar_presencas

somente_treinador = perfil_required(Usuario.Perfil.TREINADOR)


@somente_treinador
@require_http_methods(['GET', 'POST'])
def registrar(request):
    treinador = treinador_do_usuario(request.user)
    form = DataPresencaForm(request.POST or request.GET or {'data': timezone.localdate()})
    if not form.is_valid():
        messages.error(request, ' '.join(form.errors.get('data', ['Data inválida.'])))
        data = timezone.localdate()
    else:
        data = form.cleaned_data['data']

    alunos = list(alunos_do_treinador(treinador))
    if request.method == 'POST' and form.is_valid():
        # Só vale id que pertence ao treinador: ids de outros alunos são simplesmente ignorados.
        escolhidos = set(request.POST.getlist('alunos'))
        selecionados = [a for a in alunos if str(a.pk) in escolhidos]
        if not selecionados:
            messages.warning(request, 'Marque ao menos um aluno.')
        else:
            r = registrar_presencas(selecionados, data, request.user)
            if r.registrados:
                messages.success(request, f'Presença registrada para {len(r.registrados)} aluno(s) em {data:%d/%m/%Y}.')
            if r.ja_presentes:
                messages.warning(request, 'Já tinham presença no dia: ' + ', '.join(str(a) for a in r.ja_presentes) + '.')
            if r.sem_matricula:
                messages.error(request, 'Sem matrícula vigente (presença não registrada): '
                               + ', '.join(str(a) for a in r.sem_matricula) + '.')
        return redirect(f"{request.path}?data={data:%Y-%m-%d}")

    presentes = {f.aluno_id: f for f in Frequencia.objects.filter(aluno__in=alunos, data=data)}
    for aluno in alunos:
        aluno.presenca = presentes.get(aluno.pk)
        aluno.pode_registrar = matricula_cobre_data(aluno, data)
    return render(request, 'frequencia/registrar.html', {
        'alunos': alunos, 'data': data, 'form': form, 'eh_hoje': data == timezone.localdate()})


@somente_treinador
def historico(request):
    treinador = treinador_do_usuario(request.user)
    meus_alunos = alunos_do_treinador(treinador, incluir_inativos=True)
    hoje = timezone.localdate()
    form = FiltroHistoricoForm(request.GET or None, alunos=meus_alunos)
    inicio, fim, aluno = hoje - timedelta(days=29), hoje, None
    if request.GET:
        if form.is_valid():
            inicio = form.cleaned_data['inicio'] or inicio
            fim = form.cleaned_data['fim'] or fim
            aluno = form.cleaned_data['aluno']
        else:
            messages.error(request, 'Confira os filtros (o aluno precisa ser um dos seus).')
    presencas = Frequencia.objects.filter(aluno__in=meus_alunos, data__gte=inicio, data__lte=fim)
    if aluno is not None:
        presencas = presencas.filter(aluno=aluno)
    presencas = presencas.select_related('aluno__usuario', 'registrado_por')
    return render(request, 'frequencia/historico.html', {
        'form': form, 'presencas': presencas, 'total': presencas.count(),
        'inicio': inicio, 'fim': fim, 'aluno': aluno})
