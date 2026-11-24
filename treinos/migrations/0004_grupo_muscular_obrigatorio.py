"""Etapa 3 de 3: limpeza. É a ÚNICA etapa que remove algo (a coluna de texto antiga).

Só chega aqui depois que a etapa 2 copiou o grupo de todos os exercícios e confirmou que
nenhum ficou sem grupo. Depois de remover o texto, a nova relação assume o nome original
'grupo_muscular' e passa a ser obrigatória, como o texto antigo era.
"""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('treinos', '0003_copiar_grupos_dos_exercicios'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='exercicio',
            name='grupo_muscular',
        ),
        migrations.RenameField(
            model_name='exercicio',
            old_name='grupo',
            new_name='grupo_muscular',
        ),
        migrations.AlterField(
            model_name='exercicio',
            name='grupo_muscular',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='exercicios',
                to='treinos.grupomuscular',
                verbose_name='grupo muscular',
            ),
        ),
    ]
