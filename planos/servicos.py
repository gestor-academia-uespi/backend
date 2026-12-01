"""Regras de negócio das matrículas (RF17, RN01, RN02). As views só chamam estas funções.

Situações guardadas: ATIVA, TRANCADA, CANCELADA. VENCIDA é calculada pela data
(Matricula.situacao_efetiva) e nunca é digitada. Matrículas não são excluídas.
"""

import calendar
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Matricula

S = Matricula.Situacao


def adicionar_meses(data, meses):
    """Soma meses a uma data, ajustando o dia quando o mês de destino é menor (31/01 + 1 = 28/02)."""
    indice = data.month - 1 + meses
    ano, mes = data.year + indice // 12, indice % 12 + 1
    dia = min(data.day, calendar.monthrange(ano, mes)[1])
    return data.replace(year=ano, month=mes, day=dia)


def vencimento_padrao(plano, data_inicio):
    """Último dia de vigência: início + duração do plano - 1 dia (mensal de 01/03 vence em 31/03)."""
    return adicionar_meses(data_inicio, plano.duracao_meses) - timedelta(days=1)


def matricula_atual(matriculas):
    """A matrícula que melhor representa o aluno: a vigente, ou a mais recente se não houver vigente.

    Recebe uma lista/queryset já carregado (use prefetch_related para não consultar por aluno).
    """
    lista = list(matriculas)
    for matricula in lista:
        if matricula.esta_vigente():
            return matricula
    return max(lista, key=lambda m: (m.data_inicio, m.pk), default=None)


def contagem_por_situacao(queryset=None):
    """{'ATIVA': n, 'VENCIDA': n, 'TRANCADA': n, 'CANCELADA': n} usando a situação efetiva (pela data)."""
    queryset = Matricula.objects.all() if queryset is None else queryset
    hoje = timezone.localdate()
    ativas = queryset.filter(situacao=S.ATIVA)
    return {
        S.ATIVA: ativas.filter(data_vencimento__gte=hoje).count(),
        S.VENCIDA: ativas.filter(data_vencimento__lt=hoje).count() + queryset.filter(situacao=S.VENCIDA).count(),
        S.TRANCADA: queryset.filter(situacao=S.TRANCADA).count(),
        S.CANCELADA: queryset.filter(situacao=S.CANCELADA).count(),
    }


def filtrar_por_situacao_efetiva(queryset, situacao):
    """Filtra matrículas pela situação considerando a data (VENCIDA = ATIVA com vencimento passado)."""
    hoje = timezone.localdate()
    if situacao == S.ATIVA:
        return queryset.filter(situacao=S.ATIVA, data_vencimento__gte=hoje)
    if situacao == S.VENCIDA:
        return queryset.filter(Q(situacao=S.ATIVA, data_vencimento__lt=hoje) | Q(situacao=S.VENCIDA))
    if situacao in (S.TRANCADA, S.CANCELADA):
        return queryset.filter(situacao=situacao)
    return queryset


def _validar_periodo(plano, data_inicio, data_vencimento):
    if data_vencimento < data_inicio:
        raise ValidationError('O vencimento não pode ser anterior ao início.')


def _tem_ativa_em_aberto(aluno, ignorar=None):
    consulta = aluno.matriculas.filter(situacao=S.ATIVA, data_vencimento__gte=timezone.localdate())
    if ignorar is not None:
        consulta = consulta.exclude(pk=ignorar.pk)
    return consulta.exists()


@transaction.atomic
def criar_matricula(aluno, plano, data_inicio, data_vencimento=None):
    """Nova matrícula ATIVA. Sem data_vencimento, usa a duração do plano."""
    if not plano.ativo:
        raise ValidationError('Este plano está inativo e não aceita novas matrículas.')
    if not aluno.usuario.is_active:
        raise ValidationError('O aluno está inativo.')
    if _tem_ativa_em_aberto(aluno):
        raise ValidationError('O aluno já possui uma matrícula ativa. Use "Renovar" para estender o acesso.')
    data_vencimento = data_vencimento or vencimento_padrao(plano, data_inicio)
    _validar_periodo(plano, data_inicio, data_vencimento)
    return Matricula.objects.create(
        aluno=aluno, plano=plano, data_inicio=data_inicio, data_vencimento=data_vencimento,
        situacao=S.ATIVA)


@transaction.atomic
def editar_matricula(matricula, plano, data_inicio, data_vencimento):
    """Corrige plano e datas. A situação muda só pelas ações (trancar, cancelar, reativar)."""
    if matricula.situacao == S.CANCELADA:
        raise ValidationError('Matrícula cancelada não pode ser editada.')
    if not plano.ativo and plano.pk != matricula.plano_id:
        raise ValidationError('Este plano está inativo.')
    _validar_periodo(plano, data_inicio, data_vencimento)
    matricula.plano, matricula.data_inicio, matricula.data_vencimento = plano, data_inicio, data_vencimento
    matricula.save(update_fields=['plano', 'data_inicio', 'data_vencimento'])
    return matricula


@transaction.atomic
def renovar_matricula(matricula, plano=None):
    """Cria a matrícula seguinte (RN02). Começa no dia após o vencimento (ou hoje, se já venceu),
    então o acesso é contínuo e volta sozinho para quem estava com a matrícula vencida."""
    if matricula.situacao != S.ATIVA:
        raise ValidationError('Só matrículas ativas ou vencidas podem ser renovadas. '
                              'Para uma trancada, use "Reativar"; para uma cancelada, cadastre uma nova.')
    plano = plano or matricula.plano
    if not plano.ativo:
        raise ValidationError('Este plano está inativo e não aceita novas matrículas.')
    if matricula.aluno.matriculas.filter(situacao=S.ATIVA, data_inicio__gt=matricula.data_vencimento).exists():
        raise ValidationError('Esta matrícula já foi renovada.')
    inicio = max(timezone.localdate(), matricula.data_vencimento + timedelta(days=1))
    return Matricula.objects.create(
        aluno=matricula.aluno, plano=plano, data_inicio=inicio,
        data_vencimento=vencimento_padrao(plano, inicio), situacao=S.ATIVA)


@transaction.atomic
def trancar_matricula(matricula):
    if matricula.situacao_efetiva != S.ATIVA:
        raise ValidationError('Só é possível trancar uma matrícula ativa.')
    matricula.situacao = S.TRANCADA
    matricula.save(update_fields=['situacao'])


@transaction.atomic
def cancelar_matricula(matricula):
    if matricula.situacao not in (S.ATIVA, S.TRANCADA):
        raise ValidationError('Esta matrícula já está cancelada.')
    matricula.situacao = S.CANCELADA
    matricula.save(update_fields=['situacao'])


@transaction.atomic
def reativar_matricula(matricula):
    """Volta uma matrícula TRANCADA para ATIVA. Cancelada não volta: cadastre uma nova."""
    if matricula.situacao != S.TRANCADA:
        raise ValidationError('Só matrículas trancadas podem ser reativadas.')
    if matricula.data_vencimento < timezone.localdate():
        raise ValidationError('O vencimento desta matrícula já passou. Cadastre uma nova matrícula.')
    if _tem_ativa_em_aberto(matricula.aluno, ignorar=matricula):
        raise ValidationError('O aluno já possui outra matrícula ativa.')
    matricula.situacao = S.ATIVA
    matricula.save(update_fields=['situacao'])


def matricula_cobre_data(aluno, data):
    """True se o aluno tinha uma matrícula ATIVA cobrindo esta data (usada ao registrar presença)."""
    return aluno.matriculas.filter(
        situacao=S.ATIVA, data_inicio__lte=data, data_vencimento__gte=data).exists()
