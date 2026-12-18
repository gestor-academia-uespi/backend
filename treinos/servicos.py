"""Regras das fichas de treino (RF08 a RF10, RN04, RN06, RN08)."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from auditoria.registro import registrar_criacoes

from .models import DiaTreino, FichaTreino, ItemTreino


@transaction.atomic
def renovar_ficha(ficha, treinador, data_validade, observacao=''):
    """Renova a ficha a partir de uma cópia (RF10, RN08).

    Tudo na mesma transação: a ficha anterior vira HISTORICO ANTES de criar a nova (senão a regra de uma
    ficha ativa por aluno daria erro) e dias, grupos e exercícios são copiados. Exercícios que foram
    inativados no catálogo não são copiados. Devolve (nova_ficha, quantidade_de_exercicios_ignorados).
    """
    if ficha.situacao != FichaTreino.Situacao.ATIVA:
        raise ValidationError('Só a ficha ativa pode ser renovada.')
    hoje = timezone.localdate()
    if data_validade <= hoje:
        raise ValidationError('A validade da nova ficha deve ser depois de hoje.')

    ficha.situacao = FichaTreino.Situacao.HISTORICO
    ficha.save(update_fields=['situacao'])

    nova = FichaTreino.objects.create(
        aluno=ficha.aluno, treinador=treinador, data_inicio=hoje, data_validade=data_validade,
        situacao=FichaTreino.Situacao.ATIVA, observacao=observacao)

    ignorados = 0
    for dia in ficha.dias.prefetch_related('grupos_musculares', 'itens__exercicio'):
        novo_dia = DiaTreino.objects.create(ficha=nova, dia_semana=dia.dia_semana, nome_treino=dia.nome_treino)
        novo_dia.grupos_musculares.set(dia.grupos_musculares.all())
        itens = []
        for item in dia.itens.all():
            if not item.exercicio.ativo:
                ignorados += 1
                continue
            itens.append(ItemTreino(
                dia=novo_dia, exercicio=item.exercicio, ordem=item.ordem, series=item.series,
                repeticoes=item.repeticoes, carga_kg=item.carga_kg, descanso_s=item.descanso_s,
                observacao=item.observacao))
        ItemTreino.objects.bulk_create(itens)
        # bulk_create não dispara sinais: registra na auditoria os exercícios copiados para a nova ficha.
        registrar_criacoes(ItemTreino.objects.filter(dia=novo_dia))
    return nova, ignorados
