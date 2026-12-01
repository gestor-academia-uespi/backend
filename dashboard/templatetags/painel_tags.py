"""Tags e filtros de template usados pelos painéis (admin, treinador e aluno)."""

from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def ativo(context, *prefixos):
    """Devolve 'ativo' quando a rota atual começa com algum dos prefixos informados.

    Uso no menu:  <a href="..." class="{% ativo 'dashboard:aluno' %}">  (casa com 'dashboard:alunos',
    'dashboard:aluno_novo' etc., então o item continua marcado nas telas internas da seção).
    """
    requisicao = context.get('request')
    rota = getattr(requisicao, 'resolver_match', None)
    if rota is None:
        return ''
    nome = f'{rota.namespace}:{rota.url_name}' if rota.namespace else rota.url_name
    return 'ativo' if any(nome.startswith(prefixo) for prefixo in prefixos) else ''


@register.filter
def inicial(usuario):
    """Primeira letra do nome (ou do e-mail), para o avatar."""
    texto = (usuario.first_name or usuario.email or '?').strip()
    return texto[:1].upper()


@register.filter
def nome_exibicao(usuario):
    return usuario.get_full_name() or usuario.email


@register.filter
def dias_texto(dias):
    """3 -> 'em 3 dias'; 0 -> 'hoje'; 1 -> 'amanhã'; -2 -> 'há 2 dias'."""
    if dias is None:
        return ''
    if dias == 0:
        return 'hoje'
    if dias == 1:
        return 'amanhã'
    if dias == -1:
        return 'ontem'
    return f'em {dias} dias' if dias > 0 else f'há {-dias} dias'
