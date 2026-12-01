"""Consultas reaproveitadas por vários painéis."""

from django.db.models import Q


def filtrar_por_nome(queryset, termo, prefixo='usuario__'):
    """Pesquisa por nome: cada palavra digitada precisa aparecer no nome ou no sobrenome.

    "ana sou" encontra Ana Souza. 'prefixo' é o caminho até o Usuario (Aluno e Treinador: 'usuario__').
    """
    for palavra in (termo or '').split():
        queryset = queryset.filter(
            Q(**{f'{prefixo}first_name__icontains': palavra})
            | Q(**{f'{prefixo}last_name__icontains': palavra})
        )
    return queryset
