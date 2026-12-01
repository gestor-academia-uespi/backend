"""Escopo dos dados de cada perfil: o que o usuário logado pode enxergar.

A regra de ouro (RN11, RNF02): nunca buscar um registro só pelo id da URL. Sempre passar pelo dono:
o treinador só alcança alunos com aluno.treinador == ele; o aluno só alcança o próprio registro.
"""

from django.core.exceptions import PermissionDenied
from django.db.models import Max, Prefetch
from django.shortcuts import get_object_or_404

from .models import Aluno, Treinador


def treinador_do_usuario(usuario):
    """Registro Treinador do usuário logado (403 se o usuário tem perfil, mas não tem o registro)."""
    try:
        return usuario.treinador
    except Treinador.DoesNotExist:
        raise PermissionDenied


def aluno_do_usuario(usuario):
    """Registro Aluno do usuário logado (403 se não existir)."""
    try:
        return usuario.aluno
    except Aluno.DoesNotExist:
        raise PermissionDenied


def alunos_do_treinador(treinador, incluir_inativos=False):
    """Alunos atualmente vinculados ao treinador, com os dados usados nas listagens.

    Cada aluno vem com: .matriculas carregadas, .ficha_ativa (ou None) e .ultima_presenca (data ou None).
    """
    from planos.models import Matricula
    from treinos.models import FichaTreino

    consulta = Aluno.objects.filter(treinador=treinador).select_related('usuario').prefetch_related(
        Prefetch('matriculas', queryset=Matricula.objects.select_related('plano')),
        Prefetch('fichas', queryset=FichaTreino.objects.filter(situacao=FichaTreino.Situacao.ATIVA),
                 to_attr='fichas_ativas'),
    ).annotate(ultima_presenca=Max('frequencias__data'))
    if not incluir_inativos:
        consulta = consulta.filter(usuario__is_active=True)
    return consulta.order_by('usuario__first_name', 'usuario__last_name', 'pk')


def preparar_alunos(alunos):
    """Calcula .matricula_atual e .ficha_ativa de cada aluno (usa os dados já carregados)."""
    from planos.servicos import matricula_atual

    lista = list(alunos)
    for aluno in lista:
        aluno.matricula_atual = matricula_atual(aluno.matriculas.all())
        aluno.ficha_ativa = aluno.fichas_ativas[0] if getattr(aluno, 'fichas_ativas', None) else None
    return lista


def aluno_do_treinador_ou_404(treinador, pk):
    """Aluno com este id SE ele for do treinador; senão 404 (não revela que o aluno existe)."""
    return get_object_or_404(Aluno.objects.select_related('usuario', 'treinador__usuario'), pk=pk, treinador=treinador)
