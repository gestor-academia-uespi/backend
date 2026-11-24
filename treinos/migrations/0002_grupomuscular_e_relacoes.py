"""Etapa 1 de 3 da troca de Exercicio.grupo_muscular (texto) por uma tabela de grupos.

Esta etapa SÓ ACRESCENTA estruturas. Nenhum dado existente é alterado ou apagado:
  - cria a tabela GrupoMuscular;
  - adiciona a coluna nova Exercicio.grupo (ainda vazia, aceita nulo);
  - adiciona a relação N:N DiaTreino.grupos_musculares;
  - relaxa o campo de texto antigo (aceita vazio) apenas para que a migration possa
    ser desfeita sem erro caso seja necessário voltar atrás.
"""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('treinos', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='GrupoMuscular',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('nome', models.CharField(max_length=60, unique=True, verbose_name='nome')),
            ],
            options={
                'verbose_name': 'grupo muscular',
                'verbose_name_plural': 'grupos musculares',
                'ordering': ['nome'],
            },
        ),
        migrations.AlterField(
            model_name='exercicio',
            name='grupo_muscular',
            field=models.CharField(blank=True, default='', max_length=60, verbose_name='grupo muscular'),
        ),
        migrations.AddField(
            model_name='exercicio',
            name='grupo',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='exercicios',
                to='treinos.grupomuscular',
                verbose_name='grupo muscular',
            ),
        ),
        migrations.AddField(
            model_name='diatreino',
            name='grupos_musculares',
            field=models.ManyToManyField(
                blank=True,
                related_name='dias',
                to='treinos.grupomuscular',
                verbose_name='grupos musculares',
            ),
        ),
    ]
