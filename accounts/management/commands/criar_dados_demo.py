"""Cria dados FICTÍCIOS para testar e apresentar o sistema.

Uso:  python manage.py criar_dados_demo
      python manage.py criar_dados_demo --senha minhasenha

Pode ser executado várias vezes: cada registro é procurado por uma chave natural (e-mail, CPF,
CREF, nome...) e só é criado se ainda não existir. Registros que já existem NUNCA são alterados,
então o que foi modificado pela interface ou pelo admin é preservado.

As datas dos cenários são relativas a HOJE no momento em que são criadas; com o passar dos dias
os cenários "envelhecem". Para reaplicar as datas e situações originais, use a opção
--redefinir-cenarios (ela SOBRESCREVE alterações feitas nesses campos).

Segurança: só roda com DEBUG=True (ambiente de desenvolvimento). Os e-mails usam o domínio
reservado @demo.academia.local, o que identifica os dados como fictícios.
"""

from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.lgpd import registrar_consentimento
from accounts.models import Aluno, Treinador, Usuario
from frequencia.models import Frequencia
from planos.models import Matricula, Plano
from treinos.models import (
    DiaSemana, DiaTreino, Exercicio, FichaTreino, GrupoMuscular, ItemTreino,
)

DOMINIO = 'demo.academia.local'
S = Matricula.Situacao

# --------------------------------------------------------------------------- dados
GRUPOS = ['Peito', 'Costas', 'Pernas', 'Glúteos', 'Ombros', 'Bíceps', 'Tríceps', 'Abdômen']

# (nome do exercício, grupo)
EXERCICIOS = [
    ('Supino reto', 'Peito'), ('Supino inclinado', 'Peito'), ('Crucifixo', 'Peito'),
    ('Puxada frontal', 'Costas'), ('Remada curvada', 'Costas'),
    ('Agachamento livre', 'Pernas'), ('Leg press', 'Pernas'), ('Cadeira extensora', 'Pernas'),
    ('Elevação pélvica', 'Glúteos'), ('Desenvolvimento com halteres', 'Ombros'),
    ('Rosca direta', 'Bíceps'), ('Tríceps pulley', 'Tríceps'), ('Prancha', 'Abdômen'),
]

# (nome, duração em meses, valor)
PLANOS = [('Mensal', 1, '99.90'), ('Trimestral', 3, '269.90'), ('Anual', 12, '899.00')]

# (e-mail, nome, sobrenome, CREF)
TREINADORES = [
    ('carlos', 'Carlos', 'Mendes', '100001-G/PI'),
    ('juliana', 'Juliana', 'Rocha', '100002-G/PI'),
]

# Cada aluno é um cenário diferente, útil para testar as regras do sistema.
#  treinador: quem acompanha hoje | historico: treinador anterior (gera histórico de vínculo)
#  matricula: (plano, início, vencimento, situação), com datas em dias relativos a hoje
#  ficha_validade: dias até a validade da ficha ativa (None = sem ficha) | presencas: dias atrás
ALUNOS = [
    dict(email='ana', nome='Ana', sobrenome='Souza', cpf='529.982.247-25',
         treinador='carlos', historico=None,
         matricula=('Trimestral', -30, 60, S.ATIVA), ficha_validade=30, presencas=[1, 3, 5, 8]),
    dict(email='bruno', nome='Bruno', sobrenome='Lima', cpf='123.456.789-09',
         treinador='carlos', historico=None,
         matricula=('Mensal', -25, 5, S.ATIVA), ficha_validade=5, presencas=[2, 4]),       # a vencer
    dict(email='carla', nome='Carla', sobrenome='Dias', cpf='111.444.777-35',
         treinador='juliana', historico='carlos',
         matricula=('Mensal', -45, -15, S.ATIVA), ficha_validade=10, presencas=[20]),       # bloqueada
    dict(email='diego', nome='Diego', sobrenome='Alves', cpf='390.533.447-05',
         treinador='juliana', historico=None,
         matricula=('Anual', -100, 265, S.ATIVA), ficha_validade=-3, presencas=[1, 2]),     # ficha vencida
    dict(email='elisa', nome='Elisa', sobrenome='Prado', cpf='987.654.321-00',
         treinador='carlos', historico=None,
         matricula=('Mensal', -10, 20, S.TRANCADA), ficha_validade=None, presencas=[]),     # trancada
    dict(email='fabio', nome='Fábio', sobrenome='Nunes', cpf='246.813.579-28',
         treinador=None, historico=None,
         matricula=None, ficha_validade=None, presencas=[]),                                # recém-cadastrado
]

# Ficha de exemplo: dia da semana -> (nome do treino, grupos, [(exercício, séries, repetições, carga, descanso)])
FICHA = {
    DiaSemana.SEGUNDA: ('Treino A', ['Peito', 'Tríceps'], [
        ('Supino reto', 4, '8-10', '40.00', 90), ('Crucifixo', 3, '12', '14.00', 60),
        ('Tríceps pulley', 3, '12', '25.00', 60)]),
    DiaSemana.QUARTA: ('Treino B', ['Costas', 'Bíceps'], [
        ('Puxada frontal', 4, '10', '45.00', 90), ('Remada curvada', 3, '10', '30.00', 90),
        ('Rosca direta', 3, '12', '15.00', 60)]),
    DiaSemana.SEXTA: ('Treino C', ['Pernas', 'Glúteos'], [
        ('Agachamento livre', 4, '8', '60.00', 120), ('Leg press', 3, '12', '120.00', 90),
        ('Elevação pélvica', 3, '15', None, 60)]),
}


class Command(BaseCommand):
    help = 'Cria dados fictícios de demonstração (seguro para rodar mais de uma vez).'

    def add_arguments(self, parser):
        parser.add_argument('--senha', default='demo12345',
                            help='Senha dos usuários fictícios (padrão: demo12345).')
        parser.add_argument('--redefinir-cenarios', action='store_true',
                            help='Reaplica datas e situações dos cenários (matrículas, validade '
                                 'das fichas e grupos dos dias), sobrescrevendo alterações nesses campos.')

    def handle(self, *args, **opcoes):
        if not settings.DEBUG:
            raise CommandError('Este comando só roda com DEBUG=True (ambiente de desenvolvimento).')

        self.senha = opcoes['senha']
        self.redefinir = opcoes['redefinir_cenarios']
        self.hoje = timezone.localdate()
        self.criados = 0
        with transaction.atomic():
            self.criar_catalogo()
            self.criar_planos()
            self.criar_admin()
            treinadores = self.criar_treinadores()
            for dados in ALUNOS:
                self.criar_aluno(dados, treinadores)

        self.stdout.write(self.style.SUCCESS(
            f'Pronto. Registros novos nesta execução: {self.criados} (0 = dados já existiam).'))
        self.stdout.write(f'Senha de todos os usuários fictícios: {self.senha}')
        treinadores = ', '.join(t[0] + '@' + DOMINIO for t in TREINADORES)
        alunos = ', '.join(a['email'] + '@' + DOMINIO for a in ALUNOS)
        self.stdout.write('Administrador: admin@' + DOMINIO)
        self.stdout.write('Treinadores:   ' + treinadores)
        self.stdout.write('Alunos:        ' + alunos)

    # ------------------------------------------------------------------ utilitários
    def obter_ou_criar(self, model, busca, padroes=None, atualizar=None):
        """Procura um registro por 'busca'. Se não existir, cria com 'busca' + 'padroes' +
        'atualizar'. Se já existir, NÃO altera nada, exceto os campos de 'atualizar' quando a
        opção --redefinir-cenarios foi usada. Devolve (objeto, foi_criado).
        Usa filter().first() (e não get_or_create) para não quebrar se, por qualquer motivo,
        já houver dois registros iguais."""
        objeto = model.objects.filter(**busca).first()
        if objeto is None:
            objeto = model.objects.create(**busca, **(padroes or {}), **(atualizar or {}))
            self.criados += 1
            return objeto, True
        if atualizar and self.redefinir:
            for campo, valor in atualizar.items():
                setattr(objeto, campo, valor)
            objeto.save()
        return objeto, False

    def data(self, dias):
        return self.hoje + timedelta(days=dias)

    # ------------------------------------------------------------------ catálogo e planos
    def criar_catalogo(self):
        grupos = {nome: self.obter_ou_criar(GrupoMuscular, {'nome': nome})[0] for nome in GRUPOS}
        for nome, grupo in EXERCICIOS:
            self.obter_ou_criar(Exercicio, {'nome': nome}, {'grupo_muscular': grupos[grupo]})

    def criar_planos(self):
        for nome, meses, valor in PLANOS:
            self.obter_ou_criar(Plano, {'nome': nome}, {'duracao_meses': meses, 'valor': Decimal(valor)})

    # ------------------------------------------------------------------ usuários
    def criar_usuario(self, prefixo, nome, sobrenome, perfil, **extras):
        email = f'{prefixo}@{DOMINIO}'
        usuario = Usuario.objects.filter(email=email).first()
        if usuario is None:
            usuario = Usuario.objects.create_user(
                email=email, password=self.senha, perfil=perfil,
                first_name=nome, last_name=sobrenome, **extras)
            self.criados += 1
        return usuario

    def criar_admin(self):
        self.criar_usuario('admin', 'Admin', 'Demo', Usuario.Perfil.ADMIN,
                           is_staff=True, is_superuser=True)

    def criar_treinadores(self):
        treinadores = {}
        for prefixo, nome, sobrenome, cref in TREINADORES:
            usuario = self.criar_usuario(prefixo, nome, sobrenome, Usuario.Perfil.TREINADOR)
            treinadores[prefixo], _ = self.obter_ou_criar(
                Treinador, {'usuario': usuario}, {'cref': cref, 'especialidade': 'Musculação'})
        return treinadores

    # ------------------------------------------------------------------ alunos e tudo que é deles
    def criar_aluno(self, dados, treinadores):
        usuario = self.criar_usuario(dados['email'], dados['nome'], dados['sobrenome'],
                                     Usuario.Perfil.ALUNO)
        aluno, _ = self.obter_ou_criar(
            Aluno, {'usuario': usuario},
            {'cpf': dados['cpf'], 'data_nascimento': self.data(-9000),
             'telefone': '86 99999-0000', 'consentimento_lgpd': True})
        # RNF03: os alunos de demonstração também têm o aceite registrado (data, hora e versão do termo).
        if not aluno.consentimentos.exists():
            registrar_consentimento(aluno, aceito=True)
            self.criados += 1

        # Vínculos: só montados na primeira vez, para não repetir trocas a cada execução.
        if not aluno.vinculos.exists():
            if dados['historico']:
                aluno.trocar_treinador(treinadores[dados['historico']], data=self.data(-90))
                self.criados += 1
            if dados['treinador']:
                aluno.trocar_treinador(treinadores[dados['treinador']], data=self.data(-30))
                self.criados += 1

        if dados['matricula']:
            self.criar_matricula(aluno, dados['matricula'])
        if dados['ficha_validade'] is not None:
            self.criar_ficha(aluno, treinadores[dados['treinador']], dados['ficha_validade'])
        for dias_atras in dados['presencas']:
            self.criar_presenca(aluno, treinadores[dados['treinador']], dias_atras)

    def criar_matricula(self, aluno, especificacao):
        nome_plano, inicio, vencimento, situacao = especificacao
        plano = Plano.objects.get(nome=nome_plano)
        # Datas relativas a hoje. Se a matrícula já existe, só muda com --redefinir-cenarios.
        self.obter_ou_criar(
            Matricula, {'aluno': aluno, 'plano': plano},
            atualizar={'data_inicio': self.data(inicio), 'data_vencimento': self.data(vencimento),
                       'situacao': situacao})

    def criar_ficha(self, aluno, treinador, dias_para_vencer):
        ficha, _ = self.obter_ou_criar(
            FichaTreino, {'aluno': aluno, 'situacao': FichaTreino.Situacao.ATIVA},
            {'treinador': treinador, 'data_inicio': self.data(-30)},
            atualizar={'data_validade': self.data(dias_para_vencer)})
        for dia_semana, (nome_treino, grupos, itens) in FICHA.items():
            dia, dia_criado = self.obter_ou_criar(
                DiaTreino, {'ficha': ficha, 'dia_semana': dia_semana}, {'nome_treino': nome_treino})
            if dia_criado or self.redefinir:
                dia.grupos_musculares.set(GrupoMuscular.objects.filter(nome__in=grupos))
            for ordem, (exercicio, series, repeticoes, carga, descanso) in enumerate(itens, start=1):
                self.obter_ou_criar(
                    ItemTreino, {'dia': dia, 'ordem': ordem},
                    {'exercicio': Exercicio.objects.get(nome=exercicio), 'series': series,
                     'repeticoes': repeticoes, 'carga_kg': Decimal(carga) if carga else None,
                     'descanso_s': descanso})

    def criar_presenca(self, aluno, treinador, dias_atras):
        dia = self.data(-dias_atras)
        if not Frequencia.objects.filter(aluno=aluno, data=dia).exists():
            # meio-dia no fuso local, para a data nunca "escorregar" para o dia vizinho
            momento = timezone.make_aware(datetime.combine(dia, time(12, 0)))
            Frequencia.objects.create(aluno=aluno, data_hora=momento, registrado_por=treinador.usuario)
            self.criados += 1
