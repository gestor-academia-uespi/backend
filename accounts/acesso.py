"""Para onde cada perfil vai depois do login e quais áreas ele pode abrir."""

from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from .models import Usuario

# Nome da rota do painel de cada perfil.
PAINEL_POR_PERFIL = {
    Usuario.Perfil.ADMIN: 'dashboard:inicio',        # /painel/
    Usuario.Perfil.TREINADOR: 'area_treinador:inicio',  # /treinador/
    Usuario.Perfil.ALUNO: 'area_aluno:inicio',       # /aluno/
}

# Prefixo de URL que cada perfil pode abrir. Usado para aceitar o ?next= do login
# só quando ele aponta para uma área do próprio perfil.
PREFIXO_POR_PERFIL = {
    Usuario.Perfil.ADMIN: '/painel/',
    Usuario.Perfil.TREINADOR: '/treinador/',
    Usuario.Perfil.ALUNO: '/aluno/',
}


def url_inicial(usuario):
    """URL do painel do perfil do usuário (ou a página inicial pública se o perfil for desconhecido)."""
    nome = PAINEL_POR_PERFIL.get(usuario.perfil)
    return reverse(nome) if nome else reverse('accounts:home')


def destino_apos_login(requisicao, usuario, proximo=''):
    """Usa o ?next= só se for seguro (mesmo site) e pertencer à área do perfil; senão, o painel."""
    prefixo = PREFIXO_POR_PERFIL.get(usuario.perfil, '')
    seguro = url_has_allowed_host_and_scheme(
        proximo, allowed_hosts={requisicao.get_host()}, require_https=requisicao.is_secure())
    if proximo and seguro and prefixo and proximo.startswith(prefixo):
        return proximo
    return url_inicial(usuario)
