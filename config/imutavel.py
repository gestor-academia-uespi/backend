"""Base para registros que só podem ser criados (nunca alterados nem apagados).

Usada pelo consentimento LGPD (RNF03) e pela auditoria (RNF04): são provas, então a regra é
"escrever uma vez e nunca mais mudar". A proteção vale para instância.save()/delete() e também para
QuerySet.update()/delete()/bulk_update(), que são os atalhos que escapam de save().
"""

from django.db import models


class RegistroImutavelError(Exception):
    """Tentativa de alterar ou apagar um registro que é imutável."""


class ImutavelQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise RegistroImutavelError('Registros imutáveis não podem ser alterados.')

    def bulk_update(self, objs, fields, batch_size=None):
        raise RegistroImutavelError('Registros imutáveis não podem ser alterados.')

    def delete(self):
        raise RegistroImutavelError('Registros imutáveis não podem ser apagados.')


class ImutavelMixin(models.Model):
    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RegistroImutavelError('Registros imutáveis não podem ser alterados.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RegistroImutavelError('Registros imutáveis não podem ser apagados.')
