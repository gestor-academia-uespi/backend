"""Atividades recentes do painel: só eventos que existem de verdade no banco (sem dados inventados)."""

from accounts.models import HistoricoVinculo
from frequencia.models import Frequencia
from planos.models import Matricula
from treinos.models import FichaTreino


def atividades_recentes(limite=8):
    """Junta os últimos eventos de quatro fontes reais e devolve os mais recentes: [(data, texto)]."""
    eventos = []
    for p in Frequencia.objects.select_related('aluno__usuario', 'registrado_por').order_by('-data_hora')[:limite]:
        eventos.append((p.data, f'Presença de {p.aluno} registrada por {p.registrado_por.get_full_name() or p.registrado_por.email}.'))
    for v in HistoricoVinculo.objects.select_related('aluno__usuario', 'treinador__usuario').order_by('-data_inicio', '-pk')[:limite]:
        eventos.append((v.data_inicio, f'{v.aluno} passou a ser acompanhado por {v.treinador}.'))
    for m in Matricula.objects.select_related('aluno__usuario', 'plano').order_by('-data_inicio', '-pk')[:limite]:
        eventos.append((m.data_inicio, f'Matrícula de {m.aluno} no plano {m.plano.nome} (início).'))
    for f in FichaTreino.objects.select_related('aluno__usuario').order_by('-data_inicio', '-pk')[:limite]:
        eventos.append((f.data_inicio, f'Ficha de treino de {f.aluno} criada.'))
    eventos.sort(key=lambda e: e[0], reverse=True)
    return eventos[:limite]
