from django.conf import settings
from django.db import models
from django.utils import timezone

from accounts.models import Aluno


class Frequencia(models.Model):
    """Presença de um aluno. Registrada manualmente por treinador ou admin (RN05)."""

    aluno = models.ForeignKey(
        Aluno,
        on_delete=models.PROTECT,
        related_name='frequencias',
    )
    data_hora = models.DateTimeField('data e hora', default=timezone.now)
    # 'data' derivada do data_hora para garantir 1 registro por dia (RN05).
    data = models.DateField('data', editable=False)
    # Quem registrou, para auditoria (RNF04). Treinador ou administrador.
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='frequencias_registradas',
        verbose_name='registrado por',
    )

    class Meta:
        verbose_name = 'frequência'
        verbose_name_plural = 'frequências'
        ordering = ['-data_hora']
        constraints = [
            # RN05: não pode haver dois registros do mesmo aluno no mesmo dia.
            models.UniqueConstraint(
                fields=['aluno', 'data'],
                name='uma_frequencia_por_aluno_por_dia',
            ),
        ]

    def save(self, *args, **kwargs):
        # Mantém 'data' sincronizada com o dia de 'data_hora', no fuso LOCAL: 02:30 UTC do dia 24
        # ainda é 23:30 do dia 23 em São Paulo. Sem a conversão, a presença cairia no dia errado.
        momento = self.data_hora
        if timezone.is_aware(momento):
            momento = timezone.localtime(momento)
        self.data = momento.date()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.aluno} em {self.data}'
