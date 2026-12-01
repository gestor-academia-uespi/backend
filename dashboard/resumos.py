"""Consultas das abas Treinos, Financeiro e Configurações do painel do administrador.

Só LEEM dados que já existem (fichas, matrículas, planos, catálogo). Nada é gravado e nenhuma
tabela nova é necessária. Os valores do Financeiro vêm dos planos das matrículas: o sistema não
registra pagamentos, então esses números são "valor contratado", não dinheiro recebido.
"""

import calendar
from decimal import Decimal

from django.db.models import Count
from django.utils import timezone

from accounts.consultas import filtrar_por_nome
from accounts.models import Aluno
from planos import avisos as avisos_matricula
from planos.models import Matricula, Plano
from treinos import avisos as avisos_ficha
from treinos.models import VALIDADE_PADRAO_DIAS, Exercicio, FichaTreino, GrupoMuscular

SITUACOES_FICHA = ('ativas', 'historico', 'todas')
FILTROS_VALIDADE = ('a_vencer', 'vencidas')


# ============================================================ Treinos
def resumo_treinos(termo='', situacao='todas', validade=''):
    """Fichas de todos os alunos (consulta do administrador) e os indicadores de validade."""
    if situacao not in SITUACOES_FICHA:
        situacao = 'todas'
    if validade not in FILTROS_VALIDADE:
        validade = ''

    base = FichaTreino.objects.select_related(
        'aluno__usuario', 'aluno__treinador__usuario', 'treinador__usuario',
    ).annotate(total_dias=Count('dias', distinct=True))

    # Indicadores: sempre calculados sobre as fichas ATIVAS, independentemente do filtro da tabela.
    ativas = list(base.filter(situacao=FichaTreino.Situacao.ATIVA))
    vencidas, a_vencer = avisos_ficha.classificar(ativas)

    fichas = filtrar_por_nome(base, termo, prefixo='aluno__usuario__')
    if situacao == 'ativas':
        fichas = fichas.filter(situacao=FichaTreino.Situacao.ATIVA).order_by('data_validade', 'pk')
    elif situacao == 'historico':
        fichas = fichas.filter(situacao=FichaTreino.Situacao.HISTORICO).order_by('-data_inicio', '-pk')
    else:
        fichas = fichas.order_by('situacao', 'data_validade', 'pk')
    if validade:
        escolhidas = vencidas if validade == 'vencidas' else a_vencer
        fichas = fichas.filter(pk__in=[f.pk for f in escolhidas])

    # Ficha em uso de cada aluno = a ficha ATIVA dele (o banco garante no máximo uma por aluno).
    # Vale para todas as linhas, inclusive as do histórico, para o administrador ver qual é a atual.
    em_uso = {f.aluno_id: f for f in ativas}
    lista = list(fichas)
    for ficha in lista:
        ficha.em_uso = em_uso.get(ficha.aluno_id)

    return {
        'fichas': lista,
        'termo': termo,
        'situacao': situacao,
        'validade': validade,
        'dias_aviso': avisos_ficha.DIAS_AVISO,
        'indicadores': {
            'ativas': len(ativas),
            'a_vencer': len(a_vencer),
            'vencidas': len(vencidas),
            'sem_ficha': avisos_ficha.alunos_sem_ficha(Aluno.objects.all()).count(),
        },
    }


# ============================================================ Financeiro
def _soma(matriculas):
    return sum((m.plano.valor for m in matriculas), Decimal('0'))


def resumo_financeiro():
    """Valores contratados nos planos das matrículas (não são pagamentos recebidos)."""
    hoje = timezone.localdate()
    primeiro_dia = hoje.replace(day=1)
    ultimo_dia = hoje.replace(day=calendar.monthrange(hoje.year, hoje.month)[1])

    vigentes = list(Matricula.objects.vigentes().select_related('plano'))
    contratadas_no_mes = list(
        Matricula.objects.filter(data_inicio__range=(primeiro_dia, ultimo_dia))
        .exclude(situacao=Matricula.Situacao.CANCELADA).select_related('plano'))
    a_vencer, vencidas = avisos_matricula.avisos_de_matricula()

    # Uma linha por plano ativo, mesmo sem matrículas, para o administrador ver todas as opções.
    por_plano = {p.pk: {'plano': p, 'matriculas': 0, 'valor': Decimal('0')} for p in Plano.objects.filter(ativo=True)}
    for matricula in vigentes:
        linha = por_plano.setdefault(
            matricula.plano_id, {'plano': matricula.plano, 'matriculas': 0, 'valor': Decimal('0')})
        linha['matriculas'] += 1
        linha['valor'] += matricula.plano.valor

    return {
        'hoje': hoje,
        'dias_aviso': avisos_matricula.DIAS_AVISO,
        'total_vigentes': len(vigentes),
        'valor_vigentes': _soma(vigentes),
        'total_mes': len(contratadas_no_mes),
        'valor_mes': _soma(contratadas_no_mes),
        'total_a_vencer': len(a_vencer),
        'valor_a_vencer': _soma(a_vencer),
        'total_vencidas': len(vencidas),
        'valor_vencidas': _soma(vencidas),
        'por_plano': sorted(por_plano.values(), key=lambda linha: (-linha['valor'], linha['plano'].nome)),
    }


# ============================================================ Configurações
def resumo_configuracoes():
    """O que o administrador mantém no sistema (planos e catálogo) e os parâmetros fixos."""
    return {
        'planos': Plano.objects.annotate(total_matriculas=Count('matriculas')).order_by('-ativo', 'nome'),
        'grupos': GrupoMuscular.objects.annotate(total_exercicios=Count('exercicios')).order_by('nome'),
        'exercicios_ativos': Exercicio.objects.filter(ativo=True).count(),
        'exercicios_inativos': Exercicio.objects.filter(ativo=False).count(),
        'validade_padrao_ficha': VALIDADE_PADRAO_DIAS,
        'dias_aviso_ficha': avisos_ficha.DIAS_AVISO,
        'dias_aviso_matricula': avisos_matricula.DIAS_AVISO,
    }
