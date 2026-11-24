"""Etapa 2 de 3: copia os dados. Nenhum exercício é apagado ou alterado além da coluna nova.

Para cada exercício, lê o texto antigo de 'grupo_muscular', cria (se ainda não existir) o
GrupoMuscular correspondente e grava a ligação em 'grupo'. O texto antigo continua intacto
até a etapa 3.

Regras de unificação das grafias:
  - espaços nas pontas e repetidos no meio são removidos ('  Pernas   e Glúteos ' -> 'Pernas e Glúteos');
  - maiúsculas/minúsculas são ignoradas ('peito', 'Peito' e 'PEITO' viram um só grupo);
  - vale a primeira grafia encontrada (pela ordem de cadastro do exercício);
  - texto vazio vira o grupo 'Não informado'.
"""

from django.db import migrations

NOME_PADRAO = 'Não informado'


def limpar(texto):
    """Remove espaços das pontas e espaços repetidos no meio."""
    return ' '.join((texto or '').split())


def copiar_grupos(apps, schema_editor):
    # Em migrations usamos o "modelo histórico" (apps.get_model), nunca o import direto.
    Exercicio = apps.get_model('treinos', 'Exercicio')
    GrupoMuscular = apps.get_model('treinos', 'GrupoMuscular')

    # chave sem distinção de maiúsculas -> GrupoMuscular. Começa com os grupos que já
    # existirem, o que permite executar esta etapa mais de uma vez sem duplicar nada.
    por_chave = {}
    for grupo in GrupoMuscular.objects.all():
        por_chave.setdefault(grupo.nome.casefold(), grupo)

    for exercicio in Exercicio.objects.order_by('id'):
        nome = limpar(exercicio.grupo_muscular) or NOME_PADRAO
        chave = nome.casefold()
        if chave not in por_chave:
            por_chave[chave], _ = GrupoMuscular.objects.get_or_create(nome=nome)
        Exercicio.objects.filter(pk=exercicio.pk).update(grupo=por_chave[chave])

    # Trava de segurança: a etapa 3 apaga o texto antigo. Se algum exercício ficou sem
    # grupo, a migration para aqui, com o texto ainda intacto.
    if Exercicio.objects.filter(grupo__isnull=True).exists():
        raise RuntimeError('Há exercícios sem grupo muscular após a cópia. Migration interrompida.')


def restaurar_texto(apps, schema_editor):
    """Desfaz a cópia: devolve o nome do grupo para o campo de texto antigo."""
    Exercicio = apps.get_model('treinos', 'Exercicio')
    for exercicio in Exercicio.objects.select_related('grupo'):
        texto = exercicio.grupo.nome if exercicio.grupo_id else ''
        Exercicio.objects.filter(pk=exercicio.pk).update(grupo_muscular=texto)


class Migration(migrations.Migration):

    dependencies = [
        ('treinos', '0002_grupomuscular_e_relacoes'),
    ]

    operations = [
        migrations.RunPython(copiar_grupos, restaurar_texto),
    ]
