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
