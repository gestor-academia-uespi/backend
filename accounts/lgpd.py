"""Termo de consentimento LGPD (RNF03): versão, texto, hash e registro do aceite.

O texto do termo fica em templates/accounts/_termo_lgpd_texto.html. Se o texto mudar, é preciso trocar
TERMO_VERSAO: um teste confere o hash do texto contra a versão e avisa quando as duas coisas saem de sincronia.
"""

import hashlib

from django.template.loader import render_to_string

from .models import ConsentimentoLGPD

TERMO_VERSAO = '1.0'


def texto_do_termo():
    return render_to_string('accounts/_termo_lgpd_texto.html')


def hash_do_termo():
    """SHA-256 do texto do termo, ignorando espaços e quebras de linha (igual no Windows e no Linux).

    Gravado junto de cada aceite: prova qual texto exato o aluno aceitou naquela versão."""
    normalizado = ' '.join(texto_do_termo().split())
    return hashlib.sha256(normalizado.encode('utf-8')).hexdigest()


def registrar_consentimento(aluno, *, aceito, registrado_por=None):
    """Grava um aceite (aceito=True) ou uma revogação (False) e mantém Aluno.consentimento_lgpd em dia.

    Cada chamada cria um registro novo e imutável (nunca se edita o anterior), então o histórico completo
    de aceites e revogações fica preservado. Deve ser chamada dentro de transaction.atomic() junto da
    operação que a originou."""
    registro = ConsentimentoLGPD.objects.create(
        aluno=aluno, aceito=aceito, versao_termo=TERMO_VERSAO, hash_termo=hash_do_termo(),
        registrado_por=registrado_por)
    if aluno.consentimento_lgpd != aceito:
        aluno.consentimento_lgpd = aceito
        aluno.save(update_fields=['consentimento_lgpd'])
    return registro
