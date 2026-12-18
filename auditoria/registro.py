"""Captura automática das alterações de matrículas, fichas de treino e frequência (RNF04).

Como funciona: sinais do Django (pre_save, post_save, post_delete, m2m_changed) observam os models da lista
MODELOS_AUDITADOS. Quem chamou save()/create()/delete() não precisa fazer nada, então nenhuma tela ou serviço
"esquece" de auditar. Os registros são gravados na MESMA transação da operação.

Limite conhecido: QuerySet.update() e bulk_create() não disparam sinais. Por isso o sistema não os usa nos
models auditados (ou registra à mão, veja registrar_criacoes_do_dia em treinos/servicos.py).
"""

import datetime
import decimal

from django.utils import timezone
from django.db.models.signals import m2m_changed, post_delete, post_save, pre_save

from .middleware import requisicao_atual
from .models import Operacao, RegistroAuditoria

# Models auditados (label em minúsculas). Fichas = ficha + dias + exercícios da ficha.
# Vínculo com treinador (RN03) também entra, pois o RNF04 do documento de requisitos o cita.
MODELOS_AUDITADOS = {
    'planos.matricula': 'Matrícula',
    'accounts.historicovinculo': 'Vínculo com treinador',
    'treinos.fichatreino': 'Ficha de treino',
    'treinos.diatreino': 'Dia da ficha',
    'treinos.itemtreino': 'Exercício da ficha',
    'frequencia.frequencia': 'Frequência',
}

# Nunca vão para a auditoria, se algum dia aparecerem num model auditado.
_PALAVRAS_SENSIVEIS = ('password', 'senha', 'token', 'secret')


def _auditado(sender):
    return sender._meta.label_lower in MODELOS_AUDITADOS


def _valor(valor, campo=None):
    """Converte para algo que o JSON aceita, sempre no MESMO formato, venha o valor da memória ou do banco.

    Sem essa padronização, 20 (em memória) e 20.00 (lido do banco) pareceriam valores diferentes e um
    salvamento sem mudança viraria uma "alteração" falsa."""
    if isinstance(valor, datetime.datetime):
        if timezone.is_aware(valor):
            valor = valor.astimezone(datetime.timezone.utc)
        return valor.isoformat()
    if isinstance(valor, (datetime.date, datetime.time)):
        return valor.isoformat()
    if isinstance(valor, decimal.Decimal):
        casas = getattr(campo, 'decimal_places', None)
        return f'{valor:.{casas}f}' if casas is not None else str(valor)
    return valor


def tirar_foto(instancia):
    """{campo: valor} de todos os campos do banco, usando o nome da coluna (FK aparece como 'aluno_id')."""
    return {
        campo.attname: _valor(getattr(instancia, campo.attname), campo)
        for campo in instancia._meta.concrete_fields
        if not campo.primary_key and not any(p in campo.name for p in _PALAVRAS_SENSIVEIS)
    }


def _descricao(instancia):
    try:
        return str(instancia)[:200]
    except Exception:  # objeto relacionado já apagado (exclusão em cascata): não impede a auditoria
        return f'{instancia._meta.verbose_name} #{instancia.pk}'


def _responsavel(instancia):
    """(usuário, origem). Dentro de uma requisição é quem está logado; fora dela (comando, shell) é o
    sistema, exceto frequência, que já guarda quem registrou."""
    requisicao = requisicao_atual.get()
    usuario, origem = None, 'sistema'
    if requisicao is not None:
        logado = getattr(requisicao, 'user', None)
        if logado is not None and logado.is_authenticated:
            usuario = logado
        origem = f'{requisicao.method} {requisicao.path}'[:200]
    if usuario is None and instancia._meta.label_lower == 'frequencia.frequencia':
        usuario = instancia.registrado_por
    return usuario, origem


def registrar(operacao, instancia, antes, depois):
    usuario, origem = _responsavel(instancia)
    return RegistroAuditoria.objects.create(
        usuario=usuario, usuario_email=usuario.email if usuario else '', operacao=operacao,
        modelo=instancia._meta.label_lower, objeto_id=str(instancia.pk), objeto_repr=_descricao(instancia),
        dados_antes=antes, dados_depois=depois, origem=origem)


def registrar_criacoes(instancias):
    """Para criações em lote (bulk_create), que não disparam sinais: audita cada instância já salva."""
    for instancia in instancias:
        registrar(Operacao.CRIACAO, instancia, None, tirar_foto(instancia))


# ------------------------------------------------------------------ sinais
def _antes_de_salvar(sender, instance, raw=False, **kwargs):
    if raw or not _auditado(sender):
        return
    instance._auditoria_antes = None
    if not instance._state.adding and instance.pk is not None:
        antigo = sender._base_manager.filter(pk=instance.pk).first()
        instance._auditoria_antes = tirar_foto(antigo) if antigo is not None else None


def _depois_de_salvar(sender, instance, created, raw=False, update_fields=None, **kwargs):
    if raw or not _auditado(sender):
        return
    depois = tirar_foto(instance)
    antes = getattr(instance, '_auditoria_antes', None)
    instance._auditoria_antes = None
    if created or antes is None:
        registrar(Operacao.CRIACAO, instance, None, depois)
        return
    campos = set(depois)
    if update_fields is not None:  # save(update_fields=[...]) só grava esses campos: só eles contam
        campos = {sender._meta.get_field(nome).attname for nome in update_fields}
    mudaram = [c for c in campos if antes.get(c) != depois.get(c)]
    if mudaram:  # salvar sem mudar nada não gera registro (evita ruído e duplicidade)
        registrar(Operacao.ALTERACAO, instance, {c: antes[c] for c in mudaram}, {c: depois[c] for c in mudaram})


def _depois_de_apagar(sender, instance, **kwargs):
    if _auditado(sender):
        registrar(Operacao.EXCLUSAO, instance, tirar_foto(instance), None)


def _grupos(dia):
    return sorted(dia.grupos_musculares.values_list('nome', flat=True))


def _grupos_alterados(sender, instance, action, reverse, **kwargs):
    """Grupos musculares do dia de treino (relação muitos-para-muitos, que não passa por post_save)."""
    if reverse or instance._meta.label_lower != 'treinos.diatreino':
        return
    if action in ('pre_add', 'pre_remove', 'pre_clear'):
        instance._auditoria_grupos_antes = _grupos(instance)
    elif action in ('post_add', 'post_remove', 'post_clear'):
        antes = getattr(instance, '_auditoria_grupos_antes', None)
        depois = _grupos(instance)
        if antes is not None and antes != depois:
            registrar(Operacao.ALTERACAO, instance, {'grupos_musculares': antes}, {'grupos_musculares': depois})


def conectar_sinais():
    """dispatch_uid evita conectar duas vezes (o que geraria registro duplicado)."""
    from treinos.models import DiaTreino
    pre_save.connect(_antes_de_salvar, dispatch_uid='auditoria_pre_save')
    post_save.connect(_depois_de_salvar, dispatch_uid='auditoria_post_save')
    post_delete.connect(_depois_de_apagar, dispatch_uid='auditoria_post_delete')
    m2m_changed.connect(_grupos_alterados, sender=DiaTreino.grupos_musculares.through,
                        dispatch_uid='auditoria_m2m_grupos')
