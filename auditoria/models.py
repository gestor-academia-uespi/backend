from django.conf import settings
from django.db import models
from django.utils import timezone

from config.imutavel import ImutavelMixin, ImutavelQuerySet


class Operacao(models.TextChoices):
    CRIACAO = 'CRIACAO', 'Criação'
    ALTERACAO = 'ALTERACAO', 'Alteração'
    EXCLUSAO = 'EXCLUSAO', 'Exclusão'


class RegistroAuditoria(ImutavelMixin, models.Model):
    """Trilha de auditoria (RNF04): quem fez o quê, quando, em qual registro, com os valores antes e depois.

    Imutável: não se edita nem se apaga (nem pelo Django Admin). Só é criado pelos sinais em
    auditoria/registro.py, dentro da mesma transação da operação auditada; se ela for desfeita
    (rollback), o registro some junto e nada é gravado como se tivesse acontecido."""

    criado_em = models.DateTimeField('data e hora', default=timezone.now, editable=False, db_index=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='+', verbose_name='usuário responsável')
    # Cópia do e-mail: continua identificando o responsável mesmo que a conta mude depois.
    usuario_email = models.CharField('e-mail do responsável', max_length=254, blank=True)
    operacao = models.CharField('operação', max_length=10, choices=Operacao.choices)
    modelo = models.CharField('tipo de registro', max_length=60, db_index=True)  # ex.: 'planos.matricula'
    objeto_id = models.CharField('id do registro', max_length=40)
    objeto_repr = models.CharField('descrição do registro', max_length=200, blank=True)
    dados_antes = models.JSONField('valores anteriores', null=True, blank=True)
    dados_depois = models.JSONField('valores posteriores', null=True, blank=True)
    origem = models.CharField('origem', max_length=200, blank=True)  # ex.: 'POST /painel/matriculas/3/trancar/'

    objects = ImutavelQuerySet.as_manager()

    class Meta:
        verbose_name = 'registro de auditoria'
        verbose_name_plural = 'registros de auditoria'
        ordering = ['-criado_em', '-pk']
        indexes = [models.Index(fields=['modelo', 'objeto_id'], name='auditoria_modelo_objeto_idx')]

    def __str__(self):
        return f'{self.get_operacao_display()} em {self.modelo} #{self.objeto_id} ({self.criado_em:%d/%m/%Y %H:%M})'
