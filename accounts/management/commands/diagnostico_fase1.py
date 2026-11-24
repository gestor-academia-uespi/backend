"""Diagnóstico da Fase 1. SOMENTE LEITURA: não altera nenhum dado.

Uso:  python manage.py diagnostico_fase1

Parte A: mostra o que a migration dos grupos musculares fará com os exercícios existentes.
Parte B: verifica se há vínculos treinador-aluno que atrapalhariam a regra de "um único
         vínculo aberto por aluno" (decisão D11).

Este comando é temporário: pode ser apagado depois que a Fase 1 for concluída.
"""

from collections import defaultdict

from django.core.management.base import BaseCommand
from django.db import connection
from django.db.models import Count

from accounts.models import Aluno, HistoricoVinculo

NOME_PADRAO = 'Não informado'


class Command(BaseCommand):
    help = 'Diagnóstico somente leitura: prévia dos grupos musculares e verificação de vínculos (D11).'

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING('PARTE A: grupos musculares (prévia da migration)'))
        self.parte_a()
        self.stdout.write('')
        self.stdout.write(self.style.MIGRATE_HEADING('PARTE B: vínculos treinador-aluno (D11)'))
        self.parte_b()
        self.stdout.write('')
        self.stdout.write('Nenhum dado foi alterado.')

    # ------------------------------------------------------------------ Parte A
    def parte_a(self):
        tabela = 'treinos_exercicio'
        with connection.cursor() as cursor:
            colunas = [c.name for c in connection.introspection.get_table_description(cursor, tabela)]
            if not colunas:
                self.stdout.write('A tabela de exercícios ainda não existe (rode "migrate" antes).')
                return
            if 'grupo_muscular_id' in colunas:
                self.stdout.write('A migration dos grupos já foi aplicada neste banco. Nada a prever.')
                return
            # SQL direto, porque o model já foi atualizado e o banco ainda tem o texto antigo.
            cursor.execute('SELECT id, nome, grupo_muscular FROM treinos_exercicio ORDER BY id')
            linhas = cursor.fetchall()

        self.stdout.write(f'Exercícios cadastrados: {len(linhas)}')
        if not linhas:
            self.stdout.write('Banco sem exercícios: a migration só cria as tabelas novas.')
            return

        # Mesma regra da migration 0003: sem espaços sobrando, sem distinguir maiúsculas,
        # vale a primeira grafia encontrada, texto vazio vira "Não informado".
        grupos = {}                       # chave -> nome oficial
        quantidade = defaultdict(int)     # chave -> nº de exercícios
        grafias = defaultdict(set)        # chave -> grafias originais encontradas
        for _id, _nome, texto in linhas:
            limpo = ' '.join((texto or '').split()) or NOME_PADRAO
            chave = limpo.casefold()
            grupos.setdefault(chave, limpo)
            quantidade[chave] += 1
            grafias[chave].add(repr(texto))

        self.stdout.write(f'Grupos que serão criados: {len(grupos)}')
        for chave, nome in grupos.items():
            extra = ''
            if len(grafias[chave]) > 1:
                extra = f'   <- unifica as grafias: {", ".join(sorted(grafias[chave]))}'
            self.stdout.write(f'  - {nome}: {quantidade[chave]} exercício(s){extra}')

    # ------------------------------------------------------------------ Parte B
    def parte_b(self):
        todos = HistoricoVinculo.objects.select_related('aluno__usuario', 'treinador__usuario')
        abertos = todos.filter(data_fim__isnull=True)
        self.stdout.write(
            f'Registros de vínculo: {todos.count()} (abertos: {abertos.count()}, '
            f'encerrados: {todos.filter(data_fim__isnull=False).count()})')

        # 1) BLOQUEIA a regra: mais de um vínculo aberto para o mesmo aluno.
        repetidos = (abertos.order_by().values('aluno').annotate(qtd=Count('id')).filter(qtd__gt=1))
        self.stdout.write('')
        self.stdout.write('1) Alunos com MAIS DE UM vínculo aberto (impedem a constraint):')
        if not repetidos:
            self.stdout.write('   nenhum')
        for r in repetidos:
            aluno = Aluno.objects.select_related('usuario').get(pk=r['aluno'])
            self.stdout.write(f'   {aluno.usuario.email}: {r["qtd"]} vínculos abertos')
            for v in abertos.filter(aluno=aluno).order_by('data_inicio', 'id'):
                self.stdout.write(f'      id={v.pk} treinador={v.treinador.usuario.email} início={v.data_inicio}')

        # 2) Datas incoerentes.
        invalidos = [v for v in todos.filter(data_fim__isnull=False) if v.data_fim < v.data_inicio]
        self.stdout.write('')
        self.stdout.write('2) Vínculos com data de fim ANTERIOR à de início:')
        if not invalidos:
            self.stdout.write('   nenhum')
        for v in invalidos:
            self.stdout.write(f'   id={v.pk} aluno={v.aluno.usuario.email} início={v.data_inicio} fim={v.data_fim}')

        # 3) Aluno com treinador definido, mas sem vínculo aberto no histórico.
        com_aberto = set(abertos.values_list('aluno_id', flat=True))
        sem_historico = [
            a for a in Aluno.objects.select_related('usuario', 'treinador__usuario')
            if a.treinador_id and a.pk not in com_aberto
        ]
        self.stdout.write('')
        self.stdout.write('3) Alunos COM treinador, mas SEM vínculo aberto no histórico (informativo):')
        if not sem_historico:
            self.stdout.write('   nenhum')
        for a in sem_historico:
            self.stdout.write(f'   {a.usuario.email} -> {a.treinador.usuario.email}')

        # 4) Vínculo aberto que não bate com o treinador atual do aluno.
        divergentes = [v for v in abertos if v.aluno.treinador_id != v.treinador_id]
        self.stdout.write('')
        self.stdout.write('4) Vínculo aberto DIFERENTE do treinador atual do aluno:')
        if not divergentes:
            self.stdout.write('   nenhum')
        for v in divergentes:
            atual = v.aluno.treinador.usuario.email if v.aluno.treinador_id else '(sem treinador)'
            self.stdout.write(
                f'   id={v.pk} aluno={v.aluno.usuario.email} vínculo={v.treinador.usuario.email} atual={atual}')

        self.stdout.write('')
        if repetidos:
            self.stdout.write(self.style.WARNING(
                'Resultado: há vínculos abertos duplicados. A constraint exigiria limpar esses dados antes.'))
        else:
            self.stdout.write(self.style.SUCCESS(
                'Resultado: nenhum vínculo aberto duplicado. A constraint de vínculo único poderia ser criada sem ajuste de dados.'))
