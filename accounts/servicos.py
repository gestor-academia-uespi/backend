"""Cadastro e edição de alunos e treinadores (RF14, RF15).

Cada operação cria/atualiza o Usuario e o Aluno/Treinador na MESMA transação: um usuário com perfil
mas sem o registro correspondente quebraria request.user.aluno / request.user.treinador.
Ninguém é excluído: a inativação usa usuario.is_active = False.
"""

from django.db import transaction

from django.core.exceptions import ValidationError

from planos.servicos import criar_matricula

from .lgpd import registrar_consentimento

from .models import Aluno, Treinador, Usuario


def separar_nome(nome_completo):
    """'Ana Maria Souza' -> ('Ana', 'Maria Souza')."""
    partes = nome_completo.split()
    return (partes[0], ' '.join(partes[1:])) if partes else ('', '')


@transaction.atomic
def cadastrar_aluno(*, nome, email, senha, cpf, data_nascimento, telefone='', consentimento_lgpd,
                    treinador=None, plano=None, data_inicio=None, registrado_por=None):
    # RNF03: sem aceite do termo não há cadastro (validado aqui também, não só no formulário).
    if not consentimento_lgpd:
        raise ValidationError('O consentimento LGPD é obrigatório para cadastrar o aluno.')
    primeiro, resto = separar_nome(nome)
    usuario = Usuario.objects.create_user(
        email=email, password=senha, perfil=Usuario.Perfil.ALUNO, first_name=primeiro, last_name=resto)
    aluno = Aluno.objects.create(
        usuario=usuario, cpf=cpf, data_nascimento=data_nascimento, telefone=telefone)
    # Grava o aceite (data, hora e versão do termo) na mesma transação do cadastro.
    registrar_consentimento(aluno, aceito=True, registrado_por=registrado_por)
    if treinador is not None:
        aluno.trocar_treinador(treinador)  # grava o primeiro vínculo no histórico (RN03)
    if plano is not None:
        criar_matricula(aluno, plano, data_inicio)
    return aluno


@transaction.atomic
def editar_aluno(aluno, *, nome, email, cpf, data_nascimento, telefone, consentimento_lgpd, senha=None,
                 registrado_por=None):
    usuario = aluno.usuario
    usuario.first_name, usuario.last_name = separar_nome(nome)
    usuario.email = email
    if senha:
        usuario.set_password(senha)
    usuario.save()
    aluno.cpf, aluno.data_nascimento, aluno.telefone = cpf, data_nascimento, telefone
    aluno.save()
    # Só registra quando o consentimento MUDOU (novo aceite ou revogação): editar outros dados não cria registro.
    if consentimento_lgpd != aluno.consentimento_lgpd:
        registrar_consentimento(aluno, aceito=consentimento_lgpd, registrado_por=registrado_por)
    return aluno


@transaction.atomic
def cadastrar_treinador(*, nome, email, senha, cref, telefone='', especialidade=''):
    primeiro, resto = separar_nome(nome)
    usuario = Usuario.objects.create_user(
        email=email, password=senha, perfil=Usuario.Perfil.TREINADOR, first_name=primeiro, last_name=resto)
    return Treinador.objects.create(usuario=usuario, cref=cref, telefone=telefone, especialidade=especialidade)


@transaction.atomic
def editar_treinador(treinador, *, nome, email, cref, telefone, especialidade, senha=None):
    usuario = treinador.usuario
    usuario.first_name, usuario.last_name = separar_nome(nome)
    usuario.email = email
    if senha:
        usuario.set_password(senha)
    usuario.save()
    treinador.cref, treinador.telefone, treinador.especialidade = cref, telefone, especialidade
    treinador.save()
    return treinador


def definir_ativo(usuario, ativo):
    """Inativa (ou reativa) o acesso. Os dados e o histórico continuam no banco."""
    usuario.is_active = ativo
    usuario.save(update_fields=['is_active'])
