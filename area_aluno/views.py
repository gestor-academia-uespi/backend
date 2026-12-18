"""Área do aluno (/aluno/): só os próprios dados, só consulta (RF02 a RF06, RN01)."""

from datetime import date, timedelta

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.escopo import aluno_do_usuario
from accounts.models import Usuario
from accounts.permissions import perfil_required
from frequencia.models import Frequencia
from planos import avisos as avisos_matricula
from planos.models import Matricula
from planos.servicos import matricula_atual
from treinos import avisos as avisos_ficha
from treinos.models import DiaSemana, FichaTreino

from .acesso import aluno_com_matricula
from .forms import ContatoForm

S = Matricula.Situacao


def _ficha_ativa(aluno):
    return aluno.fichas.filter(situacao=FichaTreino.Situacao.ATIVA).select_related('treinador__usuario').first()


def _dias_da_ficha(ficha):
    return {d.dia_semana: d for d in ficha.dias.prefetch_related('grupos_musculares', 'itens__exercicio__grupo_muscular')}


def _avisos(aluno, ficha, matricula):
    """Avisos de ficha (RN07) e de matrícula, no formato [(nivel, texto)]."""
    avisos = []
    if ficha is not None:
        if ficha.esta_vencida():
            avisos.append(('perigo', 'Sua ficha está vencida. Fale com seu treinador para renová-la.'))
        elif ficha.dias_para_vencer() <= avisos_ficha.DIAS_AVISO:
            avisos.append(('aviso', f'Sua ficha vence em {ficha.dias_para_vencer()} dia(s) ({ficha.data_validade:%d/%m/%Y}).'))
    if matricula is not None:
        restantes = (matricula.data_vencimento - timezone.localdate()).days
        if 0 <= restantes <= avisos_matricula.DIAS_AVISO:
            avisos.append(('aviso', f'Sua matrícula vence em {restantes} dia(s) ({matricula.data_vencimento:%d/%m/%Y}). Procure a recepção para renovar.'))
    return avisos


@perfil_required(Usuario.Perfil.ALUNO)
def bloqueado(request):
    """Página única de quem está sem matrícula vigente (RN01). Mostra só a situação e a orientação."""
    aluno = aluno_do_usuario(request.user)
    if aluno.tem_matricula_vigente():
        return redirect('area_aluno:inicio')
    matricula = matricula_atual(aluno.matriculas.select_related('plano'))
    situacao = matricula.situacao_efetiva if matricula else None
    if matricula and situacao == S.ATIVA:  # ativa, mas ainda não começou
        mensagem = f'Sua matrícula começa em {matricula.data_inicio:%d/%m/%Y}.'
    elif situacao == S.VENCIDA:
        mensagem = f'Sua matrícula venceu em {matricula.data_vencimento:%d/%m/%Y}.'
    elif situacao == S.TRANCADA:
        mensagem = 'Sua matrícula está trancada.'
    elif situacao == S.CANCELADA:
        mensagem = 'Sua matrícula foi cancelada.'
    else:
        mensagem = 'Você ainda não possui matrícula.'
    return render(request, 'aluno/bloqueado.html', {'mensagem': mensagem}, status=200)


@aluno_com_matricula
def inicio(request):
    aluno = request.aluno
    hoje = timezone.localdate()
    ficha = _ficha_ativa(aluno)
    matricula = matricula_atual(aluno.matriculas.select_related('plano'))
    dia_hoje = _dias_da_ficha(ficha).get(hoje.weekday()) if ficha else None
    return render(request, 'aluno/inicio.html', {
        'aluno': aluno, 'ficha': ficha, 'matricula': matricula, 'dia': dia_hoje,
        'dia_nome': DiaSemana(hoje.weekday()).label, 'avisos': _avisos(aluno, ficha, matricula),
        'presencas_mes': Frequencia.objects.filter(aluno=aluno, data__gte=hoje.replace(day=1)).count(),
    })


@aluno_com_matricula
def ficha(request):
    aluno = request.aluno
    ficha_atual = _ficha_ativa(aluno)
    dias, dia, abas = {}, None, []
    hoje = timezone.localdate().weekday()
    if ficha_atual:
        dias = _dias_da_ficha(ficha_atual)
        try:
            escolhido = int(request.GET.get('dia', hoje))
        except ValueError:
            escolhido = hoje
        if escolhido not in range(7):
            escolhido = hoje
        dia = dias.get(escolhido)
        abas = [(n, rotulo, n in dias, n == escolhido) for n, rotulo in DiaSemana.choices]
    return render(request, 'aluno/ficha.html', {
        'ficha': ficha_atual, 'dia': dia, 'abas': abas,
        'dia_escolhido': DiaSemana(escolhido).label if ficha_atual else '', 'avisos': _avisos(aluno, ficha_atual, None)})


@aluno_com_matricula
def ficha_anterior(request, pk):
    # Busca pelo dono: o aluno nunca abre ficha de outro aluno, mesmo digitando o id.
    ficha_obj = get_object_or_404(FichaTreino.objects.select_related('treinador__usuario'), pk=pk, aluno=request.aluno)
    dias = ficha_obj.dias.prefetch_related('grupos_musculares', 'itens__exercicio__grupo_muscular')
    return render(request, 'aluno/ficha_anterior.html', {'ficha': ficha_obj, 'dias': dias})


@aluno_com_matricula
def historico(request):
    aluno = request.aluno
    hoje = timezone.localdate()
    try:
        inicio = date.fromisoformat(request.GET['inicio']) if request.GET.get('inicio') else hoje - timedelta(days=89)
        fim = date.fromisoformat(request.GET['fim']) if request.GET.get('fim') else hoje
    except ValueError:
        messages.error(request, 'Data inválida no filtro.')
        inicio, fim = hoje - timedelta(days=89), hoje
    if inicio > fim:
        messages.error(request, 'A data inicial não pode ser depois da final.')
        inicio, fim = hoje - timedelta(days=89), hoje
    presencas = Frequencia.objects.filter(aluno=aluno, data__gte=inicio, data__lte=fim)
    return render(request, 'aluno/historico.html', {
        'presencas': presencas, 'total': presencas.count(), 'inicio': inicio, 'fim': fim,
        'fichas_anteriores': aluno.fichas.filter(situacao=FichaTreino.Situacao.HISTORICO).order_by('-data_inicio', '-pk'),
    })


@aluno_com_matricula
def dados(request):
    aluno = request.aluno
    form = ContatoForm(request.POST or None, instance=aluno)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Telefone atualizado.')
        return redirect('area_aluno:dados')
    return render(request, 'aluno/dados.html', {
        'aluno': aluno, 'form': form, 'matricula': matricula_atual(aluno.matriculas.select_related('plano')),
        'consentimento_atual': aluno.consentimentos.first()})
