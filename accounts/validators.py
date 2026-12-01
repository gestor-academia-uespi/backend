"""Validações e formatação de CPF e CREF, usadas nos cadastros (feitas no servidor)."""

import re

from django.core.exceptions import ValidationError

_REGEX_CREF = re.compile(r'^\d{6}-[GP]/[A-Z]{2}$')


def somente_digitos(texto):
    return re.sub(r'\D', '', texto or '')


def formatar_cpf(texto):
    """'52998224725' -> '529.982.247-25'. Devolve o texto original se não tiver 11 dígitos."""
    d = somente_digitos(texto)
    if len(d) != 11:
        return texto
    return f'{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}'


def cpf_valido(texto):
    """Confere tamanho, sequências repetidas (111.111.111-11) e os dois dígitos verificadores."""
    d = somente_digitos(texto)
    if len(d) != 11 or d == d[0] * 11:
        return False
    for tamanho in (9, 10):
        soma = sum(int(d[i]) * (tamanho + 1 - i) for i in range(tamanho))
        digito = (soma * 10 % 11) % 10
        if digito != int(d[tamanho]):
            return False
    return True


def validar_cpf(texto):
    if not cpf_valido(texto):
        raise ValidationError('Informe um CPF válido.', code='cpf_invalido')


def normalizar_cref(texto):
    return (texto or '').strip().upper()


def validar_cref(texto):
    """Formato do CREF: 6 dígitos, hífen, G (graduado) ou P (provisionado), barra e a UF. Ex.: 123456-G/PI."""
    if not _REGEX_CREF.match(normalizar_cref(texto)):
        raise ValidationError('Informe o CREF no formato 123456-G/PI.', code='cref_invalido')
