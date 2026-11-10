from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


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

    def __str__(self):
        return f'{self.aluno} → {self.treinador} (desde {self.data_inicio})'
