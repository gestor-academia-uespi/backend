"""Consulta da trilha de auditoria (RNF04). Somente administrador; ninguém edita nem apaga registros."""

from django import forms
from django.apps import apps
from django.core.paginator import Paginator
from django.shortcuts import render
from django.utils import timezone

from accounts.models import Usuario
from accounts.permissions import perfil_required

from .models import Operacao, RegistroAuditoria
from .registro import MODELOS_AUDITADOS

POR_PAGINA = 50


class FiltroAuditoriaForm(forms.Form):
    modelo = forms.ChoiceField(label='Tipo de registro', required=False,
                               choices=[('', 'Todos')] + [(k, v) for k, v in MODELOS_AUDITADOS.items()])
    operacao = forms.ChoiceField(label='Operação', required=False, choices=[('', 'Todas')] + Operacao.choices)
    usuario = forms.CharField(label='Responsável (e-mail)', required=False)
    objeto = forms.CharField(label='Id do registro', required=False)
    de = forms.DateField(label='De', required=False, widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    ate = forms.DateField(label='Até', required=False, widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))

    def clean(self):
        dados = super().clean()
        if dados.get('de') and dados.get('ate') and dados['de'] > dados['ate']:
            raise forms.ValidationError('A data inicial não pode ser depois da final.')
        return dados


def _rotulo_do_campo(modelo, coluna):
    """'situacao' -> 'Situação' (o nome amigável do campo no model). Se não achar, mostra a coluna."""
    try:
        for campo in apps.get_model(modelo)._meta.concrete_fields:
            if campo.attname == coluna:
                return str(campo.verbose_name).capitalize()
    except LookupError:
        pass
    return coluna


def _linhas(registro):
    """Transforma os JSON de antes/depois em linhas (campo, antes, depois) para a tela."""
    antes, depois = registro.dados_antes or {}, registro.dados_depois or {}
    return [{'campo': _rotulo_do_campo(registro.modelo, c), 'antes': antes.get(c, '—'), 'depois': depois.get(c, '—')}
            for c in sorted(set(antes) | set(depois))]


@perfil_required(Usuario.Perfil.ADMIN)
def lista(request):
    form = FiltroAuditoriaForm(request.GET or None)
    consulta = RegistroAuditoria.objects.all()
    if request.GET and form.is_valid():
        d = form.cleaned_data
        if d['modelo']:
            consulta = consulta.filter(modelo=d['modelo'])
        if d['operacao']:
            consulta = consulta.filter(operacao=d['operacao'])
        if d['usuario']:
            consulta = consulta.filter(usuario_email__icontains=d['usuario'].strip())
        if d['objeto']:
            consulta = consulta.filter(objeto_id=d['objeto'].strip())
        if d['de']:
            consulta = consulta.filter(criado_em__gte=timezone.make_aware(
                timezone.datetime.combine(d['de'], timezone.datetime.min.time())))
        if d['ate']:
            fim = timezone.datetime.combine(d['ate'], timezone.datetime.max.time())
            consulta = consulta.filter(criado_em__lte=timezone.make_aware(fim))
    pagina = Paginator(consulta, POR_PAGINA).get_page(request.GET.get('pagina'))
    for registro in pagina:
        registro.linhas = _linhas(registro)
        registro.modelo_rotulo = MODELOS_AUDITADOS.get(registro.modelo, registro.modelo)
    params = request.GET.copy()
    params.pop('pagina', None)
    return render(request, 'auditoria/lista.html', {'form': form, 'pagina': pagina, 'consulta_params': params.urlencode()})
