"""Formulários do painel do administrador. Toda validação é feita no servidor."""
from treinos.models import Exercicio, GrupoMuscular
from django import forms
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.utils import timezone

from accounts.lgpd import TERMO_VERSAO
from accounts.models import Aluno, Treinador, Usuario
from accounts.validators import (
    cpf_valido, formatar_cpf, normalizar_cref, somente_digitos, validar_cpf, validar_cref,
)
from planos.models import Matricula, Plano

CAMPO_DATA = forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')


def _email_em_uso(email, ignorar_usuario=None):
    consulta = Usuario.objects.filter(email__iexact=email)
    if ignorar_usuario is not None:
        consulta = consulta.exclude(pk=ignorar_usuario.pk)
    return consulta.exists()


class _CadastroPessoaForm(forms.Form):
    """Campos comuns a aluno e treinador: nome, e-mail e senha."""

    nome = forms.CharField(label='Nome completo', max_length=250,
                           widget=forms.TextInput(attrs={'autocomplete': 'off'}))
    email = forms.EmailField(label='E-mail', max_length=254)
    senha = forms.CharField(label='Senha', strip=False, required=False,
                            widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))
    senha_confirmacao = forms.CharField(label='Confirmar senha', strip=False, required=False,
                                        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))

    def __init__(self, *args, instance=None, **kwargs):
        """instance: Aluno ou Treinador em edição (None = cadastro novo)."""
        self.instance = instance
        super().__init__(*args, **kwargs)
        editando = instance is not None
        self.fields['senha'].required = not editando
        self.fields['senha_confirmacao'].required = not editando
        if editando:
            self.fields['senha'].label = 'Nova senha (opcional)'
            self.fields['senha'].help_text = 'Deixe em branco para manter a senha atual.'
            self.fields['senha_confirmacao'].label = 'Confirmar nova senha'
            usuario = instance.usuario
            self.initial.setdefault('nome', usuario.get_full_name())
            self.initial.setdefault('email', usuario.email)

    @property
    def usuario_atual(self):
        return self.instance.usuario if self.instance else None

    def clean_nome(self):
        nome = ' '.join(self.cleaned_data['nome'].split())
        partes = nome.split(' ', 1)
        if len(partes) < 2:
            raise ValidationError('Informe o nome e o sobrenome.')
        if len(partes[0]) > 150 or len(partes[1]) > 150:
            raise ValidationError('Nome muito longo.')
        return nome

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if _email_em_uso(email, self.usuario_atual):
            raise ValidationError('Já existe um usuário com este e-mail.')
        return email

    def clean(self):
        dados = super().clean()
        senha, confirmacao = dados.get('senha'), dados.get('senha_confirmacao')
        if senha or confirmacao:
            if senha != confirmacao:
                self.add_error('senha_confirmacao', 'As senhas não conferem.')
            elif senha:
                try:
                    password_validation.validate_password(senha, self.usuario_atual)
                except ValidationError as erro:
                    self.add_error('senha', erro)
        return dados


class AlunoForm(_CadastroPessoaForm):
    cpf = forms.CharField(label='CPF', max_length=14, widget=forms.TextInput(attrs={'placeholder': '000.000.000-00'}))
    data_nascimento = forms.DateField(label='Data de nascimento', widget=CAMPO_DATA)
    telefone = forms.CharField(label='Telefone', max_length=20, required=False,
                               widget=forms.TextInput(attrs={'placeholder': '(86) 90000-0000'}))
    consentimento_lgpd = forms.BooleanField(
        label='O aluno leu e concorda com o termo de consentimento para tratamento dos dados pessoais (LGPD).',
        required=False)
    # Versão do termo que estava na tela quando o admin marcou o aceite. Opcional: se vier e for diferente da
    # versão atual, o aceite é recusado (a página ficou desatualizada).
    versao_termo = forms.CharField(widget=forms.HiddenInput, required=False)
    # Só no cadastro novo (opcionais):
    treinador = forms.ModelChoiceField(label='Treinador responsável', queryset=Treinador.objects.none(),
                                       required=False, empty_label='— Definir depois —')
    plano = forms.ModelChoiceField(label='Plano', queryset=Plano.objects.none(), required=False,
                                   empty_label='— Matricular depois —')
    data_inicio = forms.DateField(label='Início da matrícula', widget=CAMPO_DATA, required=False)

    ORDEM = ['nome', 'email', 'senha', 'senha_confirmacao', 'cpf', 'data_nascimento', 'telefone',
             'treinador', 'plano', 'data_inicio', 'consentimento_lgpd', 'versao_termo']

    def __init__(self, *args, instance=None, **kwargs):
        super().__init__(*args, instance=instance, **kwargs)
        if instance is not None:
            for campo in ('treinador', 'plano', 'data_inicio'):
                del self.fields[campo]  # vínculo e matrícula têm telas próprias
            self.initial.setdefault('cpf', instance.cpf)
            self.initial.setdefault('data_nascimento', instance.data_nascimento)
            self.initial.setdefault('telefone', instance.telefone)
            self.initial.setdefault('consentimento_lgpd', instance.consentimento_lgpd)
        else:
            self.fields['consentimento_lgpd'].required = True  # RNF03: obrigatório no cadastro
            self.fields['consentimento_lgpd'].error_messages['required'] = (
                'O consentimento LGPD é obrigatório para cadastrar o aluno.')
            self.fields['treinador'].queryset = Treinador.objects.filter(usuario__is_active=True).select_related('usuario')
            self.fields['plano'].queryset = Plano.objects.all()  # planos vêm do banco
            self.initial.setdefault('data_inicio', timezone.localdate())
        self.initial.setdefault('versao_termo', TERMO_VERSAO)
        self.order_fields(self.ORDEM)

    def clean_versao_termo(self):
        versao = self.cleaned_data.get('versao_termo')
        if versao and versao != TERMO_VERSAO:
            raise ValidationError('O termo de consentimento foi atualizado. Recarregue a página e leia o novo texto.')
        return TERMO_VERSAO

    def clean_cpf(self):
        bruto = self.cleaned_data['cpf']
        cpf = formatar_cpf(bruto)
        alterado = self.instance is None or somente_digitos(self.instance.cpf) != somente_digitos(bruto)
        if alterado:
            # Em edição só exige CPF válido se ele foi alterado (não trava dados antigos).
            validar_cpf(bruto)
        elif not cpf_valido(bruto):
            cpf = self.instance.cpf
        duplicados = Aluno.objects.filter(cpf__in={cpf, somente_digitos(cpf)})
        if self.instance is not None:
            duplicados = duplicados.exclude(pk=self.instance.pk)
        if duplicados.exists():
            raise ValidationError('Já existe um aluno cadastrado com este CPF.')
        return cpf

    def clean_data_nascimento(self):
        data = self.cleaned_data['data_nascimento']
        if data >= timezone.localdate():
            raise ValidationError('A data de nascimento deve estar no passado.')
        if data.year < 1900:
            raise ValidationError('Data de nascimento inválida.')
        return data

    def clean(self):
        dados = super().clean()
        if self.instance is None:
            plano, inicio = dados.get('plano'), dados.get('data_inicio')
            if plano and not plano.ativo:
                self.add_error('plano', 'Este plano está inativo.')
            if plano and not inicio:
                self.add_error('data_inicio', 'Informe a data de início da matrícula.')
        return dados


class TreinadorForm(_CadastroPessoaForm):
    cref = forms.CharField(label='CREF', max_length=20, widget=forms.TextInput(attrs={'placeholder': '123456-G/PI'}))
    telefone = forms.CharField(label='Telefone', max_length=20, required=False)
    especialidade = forms.CharField(label='Especialidade', max_length=100, required=False)

    def __init__(self, *args, instance=None, **kwargs):
        super().__init__(*args, instance=instance, **kwargs)
        if instance is not None:
            self.initial.setdefault('cref', instance.cref)
            self.initial.setdefault('telefone', instance.telefone)
            self.initial.setdefault('especialidade', instance.especialidade)

    def clean_cref(self):
        cref = normalizar_cref(self.cleaned_data['cref'])
        validar_cref(cref)
        duplicados = Treinador.objects.filter(cref__iexact=cref)
        if self.instance is not None:
            duplicados = duplicados.exclude(pk=self.instance.pk)
        if duplicados.exists():
            raise ValidationError('Já existe um treinador com este CREF.')
        return cref


class VinculoForm(forms.Form):
    """Escolhe o treinador responsável por um aluno (ou nenhum, para remover o vínculo)."""

    treinador = forms.ModelChoiceField(label='Treinador responsável', queryset=Treinador.objects.none(),
                                       required=False, empty_label='— Sem treinador (remover vínculo) —')

    def __init__(self, *args, aluno, **kwargs):
        super().__init__(*args, **kwargs)
        self.aluno = aluno
        ativos = Treinador.objects.filter(usuario__is_active=True)
        if aluno.treinador_id:  # o treinador atual continua na lista mesmo se foi inativado
            ativos = Treinador.objects.filter(usuario__is_active=True) | Treinador.objects.filter(pk=aluno.treinador_id)
        self.fields['treinador'].queryset = ativos.select_related('usuario').order_by(
            'usuario__first_name', 'usuario__last_name')
        self.initial.setdefault('treinador', aluno.treinador_id)

    def clean_treinador(self):
        treinador = self.cleaned_data['treinador']
        if treinador is not None and not treinador.usuario.is_active and treinador.pk != self.aluno.treinador_id:
            raise ValidationError('Este treinador está inativo.')
        return treinador


class MatriculaForm(forms.Form):
    """Cadastro e edição de matrícula (as regras ficam em planos/servicos.py)."""

    aluno = forms.ModelChoiceField(label='Aluno', queryset=Aluno.objects.none())
    plano = forms.ModelChoiceField(label='Plano', queryset=Plano.objects.none())
    data_inicio = forms.DateField(label='Data de início', widget=CAMPO_DATA)
    data_vencimento = forms.DateField(
        label='Data de vencimento', widget=CAMPO_DATA, required=False,
        help_text='Deixe em branco para calcular pela duração do plano.')

    def __init__(self, *args, instance=None, aluno=None, **kwargs):
        self.instance = instance
        super().__init__(*args, **kwargs)
        alunos = Aluno.objects.filter(usuario__is_active=True).select_related('usuario').order_by(
            'usuario__first_name', 'usuario__last_name')
        self.fields['aluno'].queryset = alunos
        self.fields['aluno'].label_from_instance = lambda a: f'{a} — {a.cpf}'
        self.fields['plano'].queryset = Plano.objects.all()  # planos vêm do banco
        self.fields['plano'].label_from_instance = (
            lambda p: f'{p.nome} · {p.duracao_meses} mes(es) · R$ {p.valor}' + ('' if p.ativo else ' (inativo)'))
        if instance is not None:
            self.fields['aluno'].disabled = True
            self.fields['aluno'].queryset = Aluno.objects.filter(pk=instance.aluno_id).select_related('usuario')
            self.initial.update(aluno=instance.aluno_id, plano=instance.plano_id,
                                data_inicio=instance.data_inicio, data_vencimento=instance.data_vencimento)
            self.fields['data_vencimento'].required = True
            self.fields['data_vencimento'].help_text = ''
        else:
            self.initial.setdefault('data_inicio', timezone.localdate())
            if aluno is not None:
                self.initial.setdefault('aluno', aluno.pk)


class RenovacaoForm(forms.Form):
    plano = forms.ModelChoiceField(label='Plano da renovação', queryset=Plano.objects.none())

    def __init__(self, *args, matricula, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['plano'].queryset = Plano.objects.all()
        self.fields['plano'].label_from_instance = (
            lambda p: f'{p.nome} · {p.duracao_meses} mes(es) · R$ {p.valor}' + ('' if p.ativo else ' (inativo)'))
        self.initial.setdefault('plano', matricula.plano_id)


class FiltroRelatorioForm(forms.Form):
    """Filtros da tela de relatórios (RF21): período da frequência e janela de vencimento."""

    inicio = forms.DateField(label='Frequência: de', widget=CAMPO_DATA, required=False)
    fim = forms.DateField(label='até', widget=CAMPO_DATA, required=False)
    dias = forms.ChoiceField(
        label='Matrículas a vencer em', required=False,
        choices=[('7', '7 dias'), ('15', '15 dias'), ('30', '30 dias'), ('60', '60 dias')])

    def clean(self):
        dados = super().clean()
        inicio, fim = dados.get('inicio'), dados.get('fim')
        if inicio and fim and inicio > fim:
            raise ValidationError('A data inicial não pode ser depois da data final.')
        return dados


class PlanoForm(forms.ModelForm):
    """Cadastro e edição de planos pelo administrador (RF16)."""

    class Meta:
        model = Plano
        fields = ['nome', 'duracao_meses', 'valor', 'ativo']
        widgets = {
            'nome': forms.TextInput(attrs={
                'placeholder': 'Ex.: Plano Mensal'
            }),
            'duracao_meses': forms.NumberInput(attrs={
                'min': 1
            }),
            'valor': forms.NumberInput(attrs={
                'min': '0.01',
                'step': '0.01'
            }),
        }

    def clean_duracao_meses(self):
        duracao = self.cleaned_data['duracao_meses']
        if duracao < 1:
            raise ValidationError(
                'A duração deve ser de pelo menos um mês.'
            )
        return duracao

    def clean_valor(self):
        valor = self.cleaned_data['valor']
        if valor <= 0:
            raise ValidationError(
                'O valor do plano deve ser maior que zero.'
            )
        return valor


class ExercicioForm(forms.ModelForm):
    """Cadastro e edição de exercícios pelo administrador (RF19)."""

    class Meta:
        model = Exercicio
        fields = [
            'nome',
            'grupo_muscular',
            'forma_execucao',
            'link_midia',
            'ativo',
        ]
        widgets = {
            'nome': forms.TextInput(attrs={
                'placeholder': 'Ex.: Supino reto'
            }),
            'forma_execucao': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Descreva como o exercício deve ser executado.'
            }),
            'link_midia': forms.URLInput(attrs={
                'placeholder': 'https://...'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['grupo_muscular'].queryset = (
            GrupoMuscular.objects.all().order_by('nome')
        )
        self.fields['grupo_muscular'].empty_label = (
            'Selecione um grupo muscular'
        )

    def clean_nome(self):
        nome = ' '.join(self.cleaned_data['nome'].split())

        consulta = Exercicio.objects.filter(nome__iexact=nome)

        if self.instance.pk:
            consulta = consulta.exclude(pk=self.instance.pk)

        if consulta.exists():
            raise ValidationError(
                'Já existe um exercício com esse nome.'
            )

        return nome
