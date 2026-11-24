from datetime import timedelta

from django.db import models
from django.utils import timezone

from accounts.models import Aluno, Treinador

# Validade padrão da ficha (DECISÃO EM ABERTO - seção 8): 45 dias, editável pelo treinador.
VALIDADE_PADRAO_DIAS = 45


def validade_padrao():
    """Retorna a data de validade padrão a partir de hoje. Usada como default da ficha."""
    return timezone.now().date() + timedelta(days=VALIDADE_PADRAO_DIAS)


class DiaSemana(models.IntegerChoices):
    SEGUNDA = 0, 'Segunda-feira'
    TERCA = 1, 'Terça-feira'
    QUARTA = 2, 'Quarta-feira'
    QUINTA = 3, 'Quinta-feira'
    SEXTA = 4, 'Sexta-feira'
    SABADO = 5, 'Sábado'
    DOMINGO = 6, 'Domingo'


class GrupoMuscular(models.Model):
    """Região muscular trabalhada (Peito, Costas, Pernas...). Cadastrada uma única vez
    e reaproveitada pelos exercícios do catálogo e pelos dias de treino."""

    nome = models.CharField('nome', max_length=60, unique=True)

    class Meta:
        verbose_name = 'grupo muscular'
        verbose_name_plural = 'grupos musculares'
        ordering = ['nome']

    def __str__(self):
        return self.nome


class Exercicio(models.Model):
    """Item do catálogo padrão mantido pelo administrador (RF19, RN09)."""

    nome = models.CharField('nome', max_length=120)
    # Cada exercício trabalha um grupo principal. PROTECT: não se apaga um grupo em uso.
    grupo_muscular = models.ForeignKey(
        GrupoMuscular,
        on_delete=models.PROTECT,
        related_name='exercicios',
        verbose_name='grupo muscular',
    )
    forma_execucao = models.TextField('forma de execução', blank=True)
    link_midia = models.URLField('link de vídeo ou imagem', blank=True)
    # RN10: exercício usado em ficha não é excluído, apenas inativado.
    ativo = models.BooleanField('ativo', default=True)

    class Meta:
        verbose_name = 'exercício'
        verbose_name_plural = 'exercícios'
        ordering = ['nome']

    def __str__(self):
        return f'{self.nome} ({self.grupo_muscular})'


class FichaTreino(models.Model):
    """Ficha de treino de um aluno. No máximo uma ativa por aluno (RN08)."""

    class Situacao(models.TextChoices):
        ATIVA = 'ATIVA', 'Ativa'
        HISTORICO = 'HISTORICO', 'Histórico'

    aluno = models.ForeignKey(
        Aluno,
        on_delete=models.PROTECT,
        related_name='fichas',
    )
    treinador = models.ForeignKey(
        Treinador,
        on_delete=models.PROTECT,
        related_name='fichas',
    )
    data_inicio = models.DateField('data de início', default=timezone.now)
    data_validade = models.DateField('data de validade', default=validade_padrao)  # RN06
    situacao = models.CharField(
        'situação',
        max_length=10,
        choices=Situacao.choices,
        default=Situacao.ATIVA,
    )
    observacao = models.TextField('observação', blank=True)

    class Meta:
        verbose_name = 'ficha de treino'
        verbose_name_plural = 'fichas de treino'
        ordering = ['-data_inicio']
        constraints = [
            # RN08: no máximo uma ficha ativa por aluno.
            models.UniqueConstraint(
                fields=['aluno'],
                condition=models.Q(situacao='ATIVA'),
                name='uma_ficha_ativa_por_aluno',
            ),
        ]

    def __str__(self):
        return f'Ficha de {self.aluno} ({self.get_situacao_display()})'

    def dias_para_vencer(self):
        """Dias até a validade (negativo se já passou). Base dos avisos RF06/RF13."""
        return (self.data_validade - timezone.localdate()).days

    def esta_vencida(self):
        """Vencida só depois do dia da validade: no próprio dia ainda vale."""
        return self.dias_para_vencer() < 0


class DiaTreino(models.Model):
    """Um dia da semana dentro de uma ficha (ex.: 'Treino A — Peito')."""

    ficha = models.ForeignKey(
        FichaTreino,
        on_delete=models.CASCADE,
        related_name='dias',
    )
    dia_semana = models.IntegerField('dia da semana', choices=DiaSemana.choices)
    nome_treino = models.CharField('nome do treino', max_length=100)
    # Um dia pode trabalhar várias regiões (Peito e Tríceps) e um grupo aparece em vários dias.
    grupos_musculares = models.ManyToManyField(
        GrupoMuscular,
        blank=True,
        related_name='dias',
        verbose_name='grupos musculares',
    )

    class Meta:
        verbose_name = 'dia de treino'
        verbose_name_plural = 'dias de treino'
        ordering = ['dia_semana']
        constraints = [
            # Um registro por dia da semana dentro da mesma ficha.
            models.UniqueConstraint(
                fields=['ficha', 'dia_semana'],
                name='um_dia_semana_por_ficha',
            ),
        ]

    def __str__(self):
        return f'{self.get_dia_semana_display()} — {self.nome_treino}'


class ItemTreino(models.Model):
    """Um exercício prescrito dentro de um dia de treino (RF08)."""

    dia = models.ForeignKey(
        DiaTreino,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    # PROTECT reforça RN10: não dá para apagar exercício usado numa ficha.
    exercicio = models.ForeignKey(
        Exercicio,
        on_delete=models.PROTECT,
        related_name='itens',
    )
    ordem = models.PositiveIntegerField('ordem', default=1)
    series = models.PositiveIntegerField('séries')
    # Texto curto: '12', '10-12', 'até a falha' (nota da seção 7).
    repeticoes = models.CharField('repetições', max_length=30)
    carga_kg = models.DecimalField(
        'carga (kg)', max_digits=6, decimal_places=2, null=True, blank=True,
    )
    descanso_s = models.PositiveIntegerField('descanso (s)', null=True, blank=True)
    observacao = models.CharField('observação', max_length=200, blank=True)

    class Meta:
        verbose_name = 'item de treino'
        verbose_name_plural = 'itens de treino'
        ordering = ['dia', 'ordem']

    def __str__(self):
        return f'{self.exercicio.nome} — {self.series}x{self.repeticoes}'
