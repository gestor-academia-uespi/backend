"""Decisão D11: um aluno só pode ter UM vínculo aberto (data_fim vazio) por vez.

Antes de criar a constraint, uma verificação confere se já existem vínculos abertos
duplicados. Se existirem, a migration PARA com uma mensagem clara e NÃO altera nenhum dado:
a correção dos registros fica a cargo de quem for responsável, para não haver mudança
silenciosa no histórico. Em um banco sem duplicados (o caso normal), nada é alterado além
da criação do índice.
"""

from django.db import migrations, models
from django.db.models import Count


def verificar_duplicados(apps, schema_editor):
    HistoricoVinculo = apps.get_model('accounts', 'HistoricoVinculo')
    duplicados = (
        HistoricoVinculo.objects.filter(data_fim__isnull=True)
        .order_by()
        .values('aluno')
        .annotate(qtd=Count('id'))
        .filter(qtd__gt=1)
    )
    ids_alunos = [d['aluno'] for d in duplicados]
    if ids_alunos:
        raise RuntimeError(
            'Existem alunos com mais de um vínculo aberto (ids de aluno: '
            f'{ids_alunos}). Corrija no Django Admin, deixando só um sem data de fim, '
            'e rode "python manage.py diagnostico_fase1" para conferir antes de migrar de novo.'
        )


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_aluno_treinador_historicovinculo_aluno_treinador'),
    ]

    operations = [
        migrations.RunPython(verificar_duplicados, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='historicovinculo',
            constraint=models.UniqueConstraint(
                condition=models.Q(('data_fim__isnull', True)),
                fields=('aluno',),
                name='um_vinculo_aberto_por_aluno',
            ),
        ),
    ]
