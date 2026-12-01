"""Fichas de treino na área do treinador (RF08 a RF10). Só alunos atualmente vinculados ao treinador."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from accounts.consultas import filtrar_por_nome
from accounts.escopo import (
    alunos_do_treinador, aluno_do_treinador_ou_404, preparar_alunos, treinador_do_usuario,
)
from accounts.models import Usuario
from accounts.permissions import perfil_required

from .construtor import ConstrutorFicha
from .forms import RenovarFichaForm
from .models import FichaTreino
from .servicos import renovar_ficha

somente_treinador = perfil_required(Usuario.Perfil.TREINADOR)


def _ficha_do_treinador_ou_404(treinador, pk):
    """Ficha cujo aluno É do treinador agora (o id da URL sozinho nunca basta)."""
    return get_object_or_404(
        FichaTreino.objects.select_related('aluno__usuario', 'treinador__usuario'),
        pk=pk, aluno__treinador=treinador)


@somente_treinador
def lista(request):
    treinador = treinador_do_usuario(request.user)
    termo = request.GET.get('q', '').strip()
    alunos = preparar_alunos(filtrar_por_nome(alunos_do_treinador(treinador), termo))
    return render(request, 'treinos/lista.html', {'alunos': alunos, 'q': termo})


@somente_treinador
@require_http_methods(['GET', 'POST'])
def nova(request, aluno_pk):
    treinador = treinador_do_usuario(request.user)
    aluno = aluno_do_treinador_ou_404(treinador, aluno_pk)
    ativa = aluno.fichas.filter(situacao=FichaTreino.Situacao.ATIVA).first()
    construtor = ConstrutorFicha(aluno, treinador, dados=request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and construtor.is_valid():
        ficha = construtor.salvar()
        messages.success(request, f'Ficha de {aluno} criada.')
        return redirect('treinos:detalhe', pk=ficha.pk)
    return render(request, 'treinos/ficha_form.html', {
        'aluno': aluno, 'c': construtor, 'ficha': None, 'ativa_existente': ativa})


@somente_treinador
def detalhe(request, pk):
    treinador = treinador_do_usuario(request.user)
    ficha = _ficha_do_treinador_ou_404(treinador, pk)
    dias = ficha.dias.prefetch_related('grupos_musculares', 'itens__exercicio__grupo_muscular')
    anteriores = ficha.aluno.fichas.exclude(pk=ficha.pk).order_by('-data_inicio', '-pk')
    return render(request, 'treinos/detalhe.html', {'ficha': ficha, 'dias': dias, 'anteriores': anteriores})


@somente_treinador
@require_http_methods(['GET', 'POST'])
def editar(request, pk):
    treinador = treinador_do_usuario(request.user)
    ficha = _ficha_do_treinador_ou_404(treinador, pk)
    if ficha.situacao != FichaTreino.Situacao.ATIVA:
        messages.error(request, 'Fichas do histórico só podem ser consultadas. Edite a ficha ativa.')
        return redirect('treinos:detalhe', pk=ficha.pk)
    construtor = ConstrutorFicha(ficha.aluno, treinador, ficha=ficha,
                                 dados=request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and construtor.is_valid():
        construtor.salvar()
        messages.success(request, 'Ficha salva.')
        return redirect('treinos:detalhe', pk=ficha.pk)
    return render(request, 'treinos/ficha_form.html', {
        'aluno': ficha.aluno, 'c': construtor, 'ficha': ficha, 'ativa_existente': None})


@somente_treinador
@require_http_methods(['GET', 'POST'])
def renovar(request, pk):
    treinador = treinador_do_usuario(request.user)
    ficha = _ficha_do_treinador_ou_404(treinador, pk)
    if ficha.situacao != FichaTreino.Situacao.ATIVA:
        messages.error(request, 'Só a ficha ativa pode ser renovada.')
        return redirect('treinos:detalhe', pk=ficha.pk)
    form = RenovarFichaForm(request.POST or None, ficha=ficha)
    if request.method == 'POST' and form.is_valid():
        try:
            nova_ficha, ignorados = renovar_ficha(
                ficha, treinador, form.cleaned_data['data_validade'], form.cleaned_data['observacao'])
        except ValidationError as erro:
            for texto in erro.messages:
                messages.error(request, texto)
            return redirect('treinos:detalhe', pk=ficha.pk)
        aviso = f' {ignorados} exercício(s) inativo(s) no catálogo não foram copiados.' if ignorados else ''
        messages.success(request, f'Ficha renovada. Ajuste cargas e exercícios se precisar.{aviso}')
        return redirect('treinos:editar', pk=nova_ficha.pk)
    return render(request, 'treinos/renovar.html', {'ficha': ficha, 'form': form})
