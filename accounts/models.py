from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models, transaction
from django.utils import timezone

from config.imutavel import ImutavelMixin, ImutavelQuerySet


class UsuarioManager(BaseUserManager):
    """Gerenciador que usa o e-mail como identificador de login."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError('O e-mail é obrigatório.')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('perfil', Usuario.Perfil.ADMIN)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superusuário precisa ter is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superusuário precisa ter is_superuser=True.')

        return self._create_user(email, password, **extra_fields)


class Usuario(AbstractUser):
    """Usuário do sistema. Login por e-mail; o perfil define o que ele vê (RNF02)."""

    class Perfil(models.TextChoices):
        ALUNO = 'ALUNO', 'Aluno'
        TREINADOR = 'TREINADOR', 'Treinador'
        ADMIN = 'ADMIN', 'Administrador'

    # Remove o username; o login passa a ser o e-mail.
    username = None
    email = models.EmailField('e-mail', unique=True)
    perfil = models.CharField('perfil', max_length=10, choices=Perfil.choices)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []  # 'email' e 'password' já são pedidos por padrão

    objects = UsuarioManager()

    class Meta:
        verbose_name = 'usuário'
        verbose_name_plural = 'usuários'

    def __str__(self):
        return f'{self.get_full_name() or self.email} ({self.get_perfil_display()})'


class Treinador(models.Model):
    """Profissional da academia. Ligado 1:1 a um Usuário de perfil TREINADOR."""

    usuario = models.OneToOneField(
        Usuario,
        on_delete=models.PROTECT,
        related_name='treinador',
    )
    cref = models.CharField('CREF', max_length=20, unique=True)
    telefone = models.CharField('telefone', max_length=20, blank=True)
    especialidade = models.CharField('especialidade', max_length=100, blank=True)

    class Meta:
        verbose_name = 'treinador'
        verbose_name_plural = 'treinadores'

    def __str__(self):
        return self.usuario.get_full_name() or self.usuario.email


class Aluno(models.Model):
    """Aluno da academia. Ligado 1:1 a um Usuário de perfil ALUNO."""

    usuario = models.OneToOneField(
        Usuario,
        on_delete=models.PROTECT,
        related_name='aluno',
    )
    # Treinador responsável atual (RN03). Pode ficar vazio até o admin vincular.
    treinador = models.ForeignKey(
        Treinador,
        on_delete=models.PROTECT,
        related_name='alunos',
        null=True,
        blank=True,
        verbose_name='treinador responsável',
    )
    cpf = models.CharField('CPF', max_length=14, unique=True)
    data_nascimento = models.DateField('data de nascimento')
    telefone = models.CharField('telefone', max_length=20, blank=True)
    consentimento_lgpd = models.BooleanField('consentimento LGPD', default=False)  # RNF03

    class Meta:
        verbose_name = 'aluno'
        verbose_name_plural = 'alunos'

    def __str__(self):
        return self.usuario.get_full_name() or self.usuario.email

    def tem_matricula_vigente(self):
        """True se o aluno tem matrícula em vigor hoje (RN01). Regra em Matricula.vigentes()."""
        return self.matriculas.vigentes().exists()

    def trocar_treinador(self, novo_treinador, data=None):
        """Define, troca ou remove (None) o treinador do aluno, registrando o histórico (RN03).

        É o ÚNICO caminho previsto para mudar o treinador: fecha o vínculo aberto (data_fim),
        abre o novo e atualiza Aluno.treinador, tudo na mesma transação. As fichas já criadas
        não são alteradas: FichaTreino.treinador continua sendo quem a criou.
        """
        data = data or timezone.localdate()
        novo_id = novo_treinador.pk if novo_treinador else None
        with transaction.atomic():
            atual = self.vinculos.filter(data_fim__isnull=True).first()
            if atual is not None:
                if atual.treinador_id == novo_id:
                    return  # já é o treinador atual: nada a registrar
                if data < atual.data_inicio:
                    raise ValueError('A data da troca não pode ser anterior ao início do vínculo atual.')
                atual.data_fim = data
                atual.save(update_fields=['data_fim'])
            if novo_treinador is not None:
                HistoricoVinculo.objects.create(aluno=self, treinador=novo_treinador, data_inicio=data)
            self.treinador = novo_treinador
            self.save(update_fields=['treinador'])


class HistoricoVinculo(models.Model):
    """Registro das trocas de treinador de um aluno (RN03). data_fim nulo = vínculo atual."""

    aluno = models.ForeignKey(
        Aluno,
        on_delete=models.CASCADE,
        related_name='vinculos',
    )
    treinador = models.ForeignKey(
        Treinador,
        on_delete=models.PROTECT,
        related_name='vinculos',
    )
    data_inicio = models.DateField('data de início')
    data_fim = models.DateField('data de fim', null=True, blank=True)

    class Meta:
        verbose_name = 'histórico de vínculo'
        verbose_name_plural = 'históricos de vínculo'
        ordering = ['-data_inicio']
        constraints = [
            # Um aluno só pode ter um vínculo aberto (data_fim vazio) por vez (RN03).
            models.UniqueConstraint(
                fields=['aluno'],
                condition=models.Q(data_fim__isnull=True),
                name='um_vinculo_aberto_por_aluno',
            ),
        ]

    def __str__(self):
        return f'{self.aluno} → {self.treinador} (desde {self.data_inicio})'


class ConsentimentoLGPD(ImutavelMixin, models.Model):
    """Registro de cada aceite (ou revogação) do termo de consentimento LGPD (RNF03).

    É imutável: um novo aceite ou revogação cria OUTRO registro, e os antigos ficam como prova.
    Aluno.consentimento_lgpd guarda só a situação atual; o histórico, com data, hora e versão do termo,
    fica aqui."""

    aluno = models.ForeignKey(Aluno, on_delete=models.PROTECT, related_name='consentimentos')
    aceito = models.BooleanField('aceito', help_text='Verdadeiro = aceite; falso = revogação.')
    versao_termo = models.CharField('versão do termo', max_length=20)
    hash_termo = models.CharField('hash do texto do termo (SHA-256)', max_length=64)
    registrado_em = models.DateTimeField('data e hora do registro', default=timezone.now, editable=False)
    registrado_por = models.ForeignKey(
        Usuario, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
        verbose_name='registrado por')

    objects = ImutavelQuerySet.as_manager()

    class Meta:
        verbose_name = 'consentimento LGPD'
        verbose_name_plural = 'consentimentos LGPD'
        ordering = ['-registrado_em', '-pk']

    def __str__(self):
        situacao = 'aceite' if self.aceito else 'revogação'
        return f'{situacao} de {self.aluno} (termo {self.versao_termo}) em {self.registrado_em:%d/%m/%Y %H:%M}'
