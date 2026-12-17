"""Registro manual de presença (RN05, RF11). A data de cada registro vem do fuso local (Frequencia.save)."""

from dataclasses import dataclass, field
from datetime import datetime, time

from django.db import IntegrityError, transaction
from django.utils import timezone

from planos.servicos import matricula_cobre_data

from .models import Frequencia


@dataclass
class ResultadoPresenca:
    registrados: list = field(default_factory=list)
    ja_presentes: list = field(default_factory=list)
    sem_matricula: list = field(default_factory=list)


def momento_do_registro(data):
    """Hoje: o instante atual. Outro dia: meio-dia daquele dia (horário local)."""
    if data == timezone.localdate():
        return timezone.now()
    return timezone.make_aware(datetime.combine(data, time(12, 0)))


def registrar_presencas(alunos, data, registrado_por, *, momento=None):
    """Registra presença em lote. Pula quem já tem presença no dia (RN05) e quem não tinha
    matrícula vigente na data (HU05). Tudo numa transação; o banco ainda garante 1 por dia."""
    resultado = ResultadoPresenca()
    momento = momento_do_registro(data) if momento is None else momento
    if timezone.is_naive(momento) or timezone.localtime(momento).date() != data:
        raise ValueError('O horário deve corresponder à data da presença.')
    with transaction.atomic():
        for aluno in alunos:
            if not matricula_cobre_data(aluno, data):
                resultado.sem_matricula.append(aluno)
                continue
            try:
                with transaction.atomic():
                    Frequencia.objects.create(aluno=aluno, data_hora=momento, registrado_por=registrado_por)
            except IntegrityError:
                resultado.ja_presentes.append(aluno)
            else:
                resultado.registrados.append(aluno)
    return resultado
