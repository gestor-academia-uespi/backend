from django.db import models
from django.utils import timezone

from accounts.models import Aluno


class Plano(models.Model):
    """Plano de assinatura mantido pelo administrador (RF16)."""

    nome = models.CharField('nome', max_length=100)
    duracao_meses = models.PositiveIntegerField('duração (meses)')
    valor = models.DecimalField('valor', max_digits=8, decimal_places=2)
    ativo = models.BooleanField('ativo', default=True)

    class Meta:
        verbose_name = 'plano'
        verbose_name_plural = 'planos'

    def __str__(self):
        return f'{self.nome} ({self.duracao_meses} meses)'


class MatriculaQuerySet(models.QuerySet):
    def vigentes(self):
        """Matrículas em vigor hoje: ATIVA e dentro do período. É a regra única de acesso
        do aluno (RN01/RN02); a situação VENCIDA é calculada pela data, não digitada (D10)."""
        hoje = timezone.localdate()
        return self.filter(
            situacao=Matricula.Situacao.ATIVA,
            data_inicio__lte=hoje,
            data_vencimento__gte=hoje,
        )


class Matricula(models.Model):
    """Matrícula do aluno em um plano. A situação controla o acesso (RN01/RN02)."""

    class Situacao(models.TextChoices):
        ATIVA = 'ATIVA', 'Ativa'
        VENCIDA = 'VENCIDA', 'Vencida'
        TRANCADA = 'TRANCADA', 'Trancada'
        CANCELADA = 'CANCELADA', 'Cancelada'

    aluno = models.ForeignKey(
        Aluno,
        on_delete=models.PROTECT,
        related_name='matriculas',
    )
    plano = models.ForeignKey(
        Plano,
        on_delete=models.PROTECT,
        related_name='matriculas',
    )
    data_inicio = models.DateField('data de início')
    data_vencimento = models.DateField('data de vencimento')
    situacao = models.CharField(
        'situação',
        max_length=10,
        choices=Situacao.choices,
        default=Situacao.ATIVA,
    )

    objects = MatriculaQuerySet.as_manager()

    class Meta:
        verbose_name = 'matrícula'
        verbose_name_plural = 'matrículas'
        ordering = ['-data_inicio']

    def __str__(self):
        return f'{self.aluno} — {self.plano} ({self.get_situacao_display()})'

    @property
    def situacao_efetiva(self):
        """Situação considerando a data: ATIVA com vencimento passado conta como VENCIDA."""
        if self.situacao == self.Situacao.ATIVA and self.data_vencimento < timezone.localdate():
            return self.Situacao.VENCIDA
        return self.situacao

    def esta_vigente(self):
        """Mesma regra de MatriculaQuerySet.vigentes(), para um objeto já carregado."""
        hoje = timezone.localdate()
        return (
            self.situacao == self.Situacao.ATIVA
            and self.data_inicio <= hoje <= self.data_vencimento
        )
