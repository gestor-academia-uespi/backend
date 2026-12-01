"""Consultas dos relatórios do administrador (RF21). Só usam dados que existem nos models."""

from datetime import timedelta

from django.db.models import Count, Max, Q
from django.utils import timezone

from accounts.models import Aluno, Treinador
from frequencia.models import Frequencia
from planos.avisos import avisos_de_matricula
from planos.models import Matricula


def alunos_ativos_e_inativos():
    """Alunos com acesso (usuário ativo) e inativados; e quantos têm matrícula vigente."""
    alunos = Aluno.objects.all()
    return {
        'ativos': alunos.filter(usuario__is_active=True).count(),
        'inativos': alunos.filter(usuario__is_active=False).count(),
        'com_matricula_vigente': Aluno.objects.filter(usuario__is_active=True, matriculas__in=Matricula.objects.vigentes()).distinct().count(),
    }


def matriculas_a_vencer(dias):
    a_vencer, _ = avisos_de_matricula(dias=dias)
    return a_vencer


def frequencia_geral(inicio, fim):
    """Presenças no período (datas inclusivas): total, alunos distintos, ranking e presenças por dia."""
    presencas = Frequencia.objects.filter(data__gte=inicio, data__lte=fim)
    por_aluno = (presencas.values('aluno', 'aluno__usuario__first_name', 'aluno__usuario__last_name')
                 .annotate(total=Count('id'), ultima=Max('data')).order_by('-total', 'aluno__usuario__first_name'))
    por_dia = presencas.values('data').annotate(total=Count('id')).order_by('data')
    dias_no_periodo = (fim - inicio).days + 1
    total = presencas.count()
    return {
        'total': total,
        'alunos_distintos': presencas.values('aluno').distinct().count(),
        'media_por_dia': round(total / dias_no_periodo, 1) if dias_no_periodo > 0 else 0,
        'ranking': list(por_aluno[:10]),
        'por_dia': list(por_dia),
        'maximo_dia': max((d['total'] for d in por_dia), default=0),
    }


def alunos_por_treinador():
    """Cada treinador com o número de alunos ativos vinculados, e quantos alunos estão sem treinador."""
    treinadores = (Treinador.objects.select_related('usuario')
                   .annotate(total=Count('alunos', filter=Q(alunos__usuario__is_active=True)))
                   .order_by('-total', 'usuario__first_name'))
    sem_treinador = Aluno.objects.filter(treinador__isnull=True, usuario__is_active=True).count()
    return list(treinadores), sem_treinador


def periodo_padrao(dias=30):
    hoje = timezone.localdate()
    return hoje - timedelta(days=dias - 1), hoje
