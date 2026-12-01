"""Avisos de matrícula (vencendo e vencidas), para o administrador."""

from django.db.models import Prefetch
from django.utils import timezone

from accounts.models import Aluno

from .models import Matricula
from .servicos import matricula_atual

DIAS_AVISO = 7  # mesma antecedência do aviso de ficha (RN07)


def alunos_com_matriculas(alunos=None):
    """Alunos ativos com as matrículas já carregadas (evita uma consulta por aluno)."""
    alunos = Aluno.objects.all() if alunos is None else alunos
    return alunos.filter(usuario__is_active=True).select_related('usuario', 'treinador__usuario').prefetch_related(
        Prefetch('matriculas', queryset=Matricula.objects.select_related('plano')))


def avisos_de_matricula(alunos=None, dias=DIAS_AVISO):
    """Devolve (a_vencer, vencidas): listas de matrículas, olhando só a matrícula atual de cada aluno.

    Assim, quem já renovou não aparece como "vencida". Ordenadas pela data de vencimento."""
    hoje = timezone.localdate()
    a_vencer, vencidas = [], []
    for aluno in alunos_com_matriculas(alunos):
        matricula = matricula_atual(aluno.matriculas.all())
        if matricula is None or matricula.situacao != Matricula.Situacao.ATIVA:
            continue
        restantes = (matricula.data_vencimento - hoje).days
        matricula.dias_restantes = restantes
        if restantes < 0:
            vencidas.append(matricula)
        elif restantes <= dias:
            a_vencer.append(matricula)
    chave = lambda m: m.data_vencimento  # noqa: E731
    return sorted(a_vencer, key=chave), sorted(vencidas, key=chave, reverse=True)
