"""Área do treinador (/treinador/): dashboard, seus alunos e avisos (RF07, RF13, RN11)."""

from django.shortcuts import render
from django.utils import timezone

from accounts.consultas import filtrar_por_nome
from accounts.escopo import (
    aluno_do_treinador_ou_404, alunos_do_treinador, preparar_alunos, treinador_do_usuario,
)
from accounts.models import Usuario
from accounts.permissions import perfil_required
from frequencia.models import Frequencia
from planos.servicos import matricula_atual
from treinos import avisos as avisos_ficha
from treinos.models import FichaTreino

somente_treinador = perfil_required(Usuario.Perfil.TREINADOR)


def _avisos(treinador):
    alunos = alunos_do_treinador(treinador)
    vencidas, a_vencer = avisos_ficha.classificar(avisos_ficha.fichas_ativas(alunos))
    sem_ficha = avisos_ficha.alunos_sem_ficha(alunos)
    return alunos, vencidas, a_vencer, sem_ficha


@somente_treinador
def inicio(request):
    treinador = treinador_do_usuario(request.user)
    alunos, vencidas, a_vencer, sem_ficha = _avisos(treinador)
    hoje = timezone.localdate()
    return render(request, 'treinador/inicio.html', {
        'total_alunos': alunos.count(),
        'presencas_hoje': Frequencia.objects.filter(aluno__in=alunos, data=hoje).count(),
        'vencidas': vencidas, 'a_vencer': a_vencer, 'sem_ficha': sem_ficha,
        'dias_aviso': avisos_ficha.DIAS_AVISO,
    })


@somente_treinador
def alunos(request):
    treinador = treinador_do_usuario(request.user)
    termo = request.GET.get('q', '').strip()
    lista = preparar_alunos(filtrar_por_nome(alunos_do_treinador(treinador), termo))
    return render(request, 'treinador/alunos.html', {'alunos': lista, 'q': termo})


@somente_treinador
def aluno_detalhe(request, pk):
    treinador = treinador_do_usuario(request.user)
    aluno = aluno_do_treinador_ou_404(treinador, pk)  # 404 se o aluno não for deste treinador
    matriculas = list(aluno.matriculas.select_related('plano'))
    fichas = list(aluno.fichas.order_by('-data_inicio', '-pk'))
    ativa = next((f for f in fichas if f.situacao == FichaTreino.Situacao.ATIVA), None)
    presencas = Frequencia.objects.filter(aluno=aluno)
    return render(request, 'treinador/aluno_detalhe.html', {
        'aluno': aluno, 'matriculas': matriculas, 'matricula_atual': matricula_atual(matriculas),
        'vinculos': aluno.vinculos.select_related('treinador__usuario'),
        'ficha_ativa': ativa, 'fichas_anteriores': [f for f in fichas if f is not ativa],
        'total_presencas': presencas.count(), 'presencas_recentes': presencas.select_related('registrado_por')[:10],
    })


@somente_treinador
def avisos(request):
    treinador = treinador_do_usuario(request.user)
    _, vencidas, a_vencer, sem_ficha = _avisos(treinador)
    return render(request, 'treinador/avisos.html', {
        'vencidas': vencidas, 'a_vencer': a_vencer, 'sem_ficha': sem_ficha, 'dias_aviso': avisos_ficha.DIAS_AVISO})
