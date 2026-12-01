"""Funções que criam dados mínimos para os TESTES do projeto (treinador e aluno válidos).

Ficam aqui para os testes dos vários apps não repetirem o mesmo código. Não são usadas pelo
sistema em funcionamento.
"""

from datetime import date

from .models import Aluno, Treinador, Usuario

SENHA = 'senha-de-teste-123'


def criar_treinador(email='treinador@teste.com', cref='000001-G/PI'):
    usuario = Usuario.objects.create_user(
        email=email, password=SENHA, perfil=Usuario.Perfil.TREINADOR)
    return Treinador.objects.create(usuario=usuario, cref=cref)


def criar_aluno(email='aluno@teste.com', cpf='111.111.111-11', treinador=None):
    usuario = Usuario.objects.create_user(
        email=email, password=SENHA, perfil=Usuario.Perfil.ALUNO)
    return Aluno.objects.create(
        usuario=usuario, cpf=cpf, data_nascimento=date(2000, 1, 1), treinador=treinador)


# ---- fábricas extras (usadas pelos testes das telas) ----
def criar_admin(email='admin@teste.com'):
    return Usuario.objects.create_user(email=email, password=SENHA, perfil=Usuario.Perfil.ADMIN, is_staff=True)


def criar_plano(nome='Mensal', meses=1, valor='99.90', ativo=True):
    from planos.models import Plano
    return Plano.objects.create(nome=nome, duracao_meses=meses, valor=valor, ativo=ativo)


def dar_matricula_vigente(aluno, plano=None, dias_restantes=20):
    """Matrícula ATIVA que vence daqui a 'dias_restantes' dias (negativo = já vencida)."""
    from datetime import timedelta

    from django.utils import timezone

    from planos.models import Matricula
    hoje = timezone.localdate()
    return Matricula.objects.create(
        aluno=aluno, plano=plano or criar_plano(nome=f'Plano {Matricula.objects.count()}'),
        data_inicio=hoje - timedelta(days=60), data_vencimento=hoje + timedelta(days=dias_restantes))


def criar_exercicio(nome='Supino reto', grupo='Peito', ativo=True):
    from treinos.models import Exercicio, GrupoMuscular
    g, _ = GrupoMuscular.objects.get_or_create(nome=grupo)
    return Exercicio.objects.create(nome=nome, grupo_muscular=g, ativo=ativo)
