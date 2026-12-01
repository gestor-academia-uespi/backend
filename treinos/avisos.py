"""Avisos de ficha de treino (RN07, RF06, RF13)."""

from .models import FichaTreino

DIAS_AVISO = 7  # RN07: avisar quando faltarem 7 dias (ou menos) para o vencimento


def fichas_ativas(alunos):
    """Fichas ativas dos alunos informados (um queryset de Aluno)."""
    return FichaTreino.objects.filter(situacao=FichaTreino.Situacao.ATIVA, aluno__in=alunos).select_related(
        'aluno__usuario', 'aluno__treinador__usuario')


def classificar(fichas, dias=DIAS_AVISO):
    """Separa as fichas em (vencidas, a_vencer) usando os métodos do model."""
    fichas = list(fichas)
    vencidas = sorted((f for f in fichas if f.esta_vencida()), key=lambda f: f.data_validade)
    a_vencer = sorted((f for f in fichas if not f.esta_vencida() and f.dias_para_vencer() <= dias),
                      key=lambda f: f.data_validade)
    return vencidas, a_vencer


def alunos_sem_ficha(alunos):
    """Alunos ativos (usuário ativo) que não têm nenhuma ficha ATIVA."""
    return alunos.filter(usuario__is_active=True).exclude(
        fichas__situacao=FichaTreino.Situacao.ATIVA).select_related('usuario')
