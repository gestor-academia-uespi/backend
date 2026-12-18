"""Painel do administrador (interface "Impulse Fit").

Todas as telas são restritas ao perfil Administrador, verificado no servidor (@somente_administrador).
As regras de negócio ficam nos serviços (accounts/servicos.py, planos/servicos.py); as views cuidam
de ler o pedido, chamar o serviço e mostrar mensagens de sucesso ou erro.
"""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts import servicos as contas
from accounts.consultas import filtrar_por_nome
from accounts.lgpd import TERMO_VERSAO
from accounts.models import Aluno, HistoricoVinculo, Treinador, Usuario
from accounts.permissions import perfil_required
from frequencia.models import Frequencia
from planos import avisos as avisos_matricula
from planos import servicos as matriculas_servico
from planos.models import Matricula, Plano
from treinos import avisos as avisos_ficha
from treinos.models import Exercicio, FichaTreino, GrupoMuscular

from . import relatorios as consultas_relatorio
from . import resumos
from .atividades import atividades_recentes
from .forms import (
    AlunoForm, ExercicioForm, FiltroRelatorioForm, MatriculaForm, PlanoForm,
    RenovacaoForm, TreinadorForm, VinculoForm,
)

somente_administrador = perfil_required(Usuario.Perfil.ADMIN)

S = Matricula.Situacao
OPCOES_SITUACAO = [(S.ATIVA, 'Ativa'), (S.VENCIDA, 'Vencida'), (S.TRANCADA, 'Trancada'), (S.CANCELADA, 'Cancelada')]


def _alunos_base():
    """Alunos com usuário, treinador e matrículas carregados (evita uma consulta por linha)."""
    return Aluno.objects.select_related('usuario', 'treinador__usuario').prefetch_related(
        Prefetch('matriculas', queryset=Matricula.objects.select_related('plano')))


def _ordem_nome(queryset):
    return queryset.order_by('usuario__first_name', 'usuario__last_name', 'pk')


def _erro_de_validacao(request, erro):
    """Mostra o(s) texto(s) de um ValidationError como mensagem de erro."""
    for texto in erro.messages:
        messages.error(request, texto)


# ============================================================ dashboard
@somente_administrador
def inicio(request):
    hoje = timezone.localdate()
    alunos = Aluno.objects.all()
    a_vencer, vencidas = avisos_matricula.avisos_de_matricula()
    contexto = {
        'total_alunos': alunos.count(),
        'alunos_inativos': alunos.filter(usuario__is_active=False).count(),
        # alunos com matrícula vigente = os que podem usar o sistema (RN01)
        'alunos_vigentes': alunos.filter(usuario__is_active=True, matriculas__in=Matricula.objects.vigentes()).distinct().count(),
        'total_treinadores': Treinador.objects.filter(usuario__is_active=True).count(),
        'por_situacao': [(rotulo, matriculas_servico.contagem_por_situacao()[valor], valor.lower())
                         for valor, rotulo in OPCOES_SITUACAO],
        'a_vencer': a_vencer,
        'vencidas': vencidas,
        'dias_aviso': avisos_matricula.DIAS_AVISO,
        'atividades': atividades_recentes(),
        'hoje': hoje,
    }
    return render(request, 'dashboard/index.html', contexto)


# ============================================================ alunos
@somente_administrador
def alunos(request):
    termo = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')
    consulta = filtrar_por_nome(_alunos_base(), termo)
    if status == 'ativos':
        consulta = consulta.filter(usuario__is_active=True)
    elif status == 'inativos':
        consulta = consulta.filter(usuario__is_active=False)
    lista = list(_ordem_nome(consulta))
    for aluno in lista:
        aluno.matricula_atual = matriculas_servico.matricula_atual(aluno.matriculas.all())
    return render(request, 'dashboard/alunos.html', {'alunos': lista, 'q': termo, 'status': status})


@somente_administrador
@require_http_methods(['GET', 'POST'])
def aluno_novo(request):
    form = AlunoForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        dados = form.cleaned_data
        try:
            aluno = contas.cadastrar_aluno(
                nome=dados['nome'], email=dados['email'], senha=dados['senha'], cpf=dados['cpf'],
                data_nascimento=dados['data_nascimento'], telefone=dados['telefone'],
                consentimento_lgpd=dados['consentimento_lgpd'], treinador=dados['treinador'],
                plano=dados['plano'], data_inicio=dados['data_inicio'], registrado_por=request.user)
        except ValidationError as erro:
            form.add_error(None, erro)
        except IntegrityError:
            form.add_error(None, 'Já existe um cadastro com este e-mail ou CPF.')
        else:
            messages.success(request, f'Aluno {aluno} cadastrado com sucesso.')
            return redirect('dashboard:aluno_detalhe', pk=aluno.pk)
    return render(request, 'dashboard/aluno_form.html', {'form': form, 'aluno': None, 'versao_termo': TERMO_VERSAO})


@somente_administrador
def aluno_detalhe(request, pk):
    aluno = get_object_or_404(_alunos_base(), pk=pk)
    matriculas = list(aluno.matriculas.all())
    ficha = aluno.fichas.filter(situacao=FichaTreino.Situacao.ATIVA).select_related('treinador__usuario').first()
    presencas = Frequencia.objects.filter(aluno=aluno)
    return render(request, 'dashboard/aluno_detalhe.html', {
        'aluno': aluno,
        'matriculas': matriculas,
        'matricula_atual': matriculas_servico.matricula_atual(matriculas),
        'vinculos': aluno.vinculos.select_related('treinador__usuario'),
        'ficha': ficha,
        'total_presencas': presencas.count(),
        'ultima_presenca': presencas.first(),
        'consentimento_atual': aluno.consentimentos.first(),  # o mais recente (aceite ou revogação)
    })


@somente_administrador
@require_http_methods(['GET', 'POST'])
def aluno_editar(request, pk):
    aluno = get_object_or_404(Aluno.objects.select_related('usuario'), pk=pk)
    form = AlunoForm(request.POST or None, instance=aluno)
    if request.method == 'POST' and form.is_valid():
        dados = form.cleaned_data
        try:
            contas.editar_aluno(
                aluno, nome=dados['nome'], email=dados['email'], cpf=dados['cpf'],
                data_nascimento=dados['data_nascimento'], telefone=dados['telefone'],
                consentimento_lgpd=dados['consentimento_lgpd'], senha=dados['senha'],
                registrado_por=request.user)
        except IntegrityError:
            form.add_error(None, 'Já existe um cadastro com este e-mail ou CPF.')
        else:
            messages.success(request, 'Dados do aluno atualizados.')
            return redirect('dashboard:aluno_detalhe', pk=aluno.pk)
    return render(request, 'dashboard/aluno_form.html', {'form': form, 'aluno': aluno, 'versao_termo': TERMO_VERSAO})


@somente_administrador
@require_http_methods(['GET', 'POST'])
def aluno_status(request, pk, ativo):
    """Inativa (ativo=False) ou reativa (ativo=True) o aluno. Nunca exclui."""
    aluno = get_object_or_404(Aluno.objects.select_related('usuario'), pk=pk)
    destino = redirect('dashboard:aluno_detalhe', pk=aluno.pk)
    if request.method == 'POST':
        if aluno.usuario.is_active == ativo:
            messages.info(request, 'O aluno já estava neste estado.')
        else:
            contas.definir_ativo(aluno.usuario, ativo)
            messages.success(request, f'Aluno {aluno} {"reativado" if ativo else "inativado"}.')
        return destino
    return render(request, 'painel/confirmar.html', {
        'titulo': 'Reativar aluno' if ativo else 'Inativar aluno',
        'pergunta': f'{"Reativar" if ativo else "Inativar"} o aluno {aluno}?',
        'detalhes': ('O aluno volta a poder entrar no sistema.' if ativo else
                     'O aluno deixa de conseguir entrar no sistema. Os dados, as matrículas e o histórico '
                     'são mantidos e ele pode ser reativado depois.'),
        'botao': 'Reativar' if ativo else 'Inativar',
        'botao_classe': 'btn-primario' if ativo else 'btn-perigo',
        'voltar': redirect('dashboard:aluno_detalhe', pk=aluno.pk).url,
    })


# ============================================================ vínculos aluno <-> treinador
@somente_administrador
def vinculos(request):
    termo = request.GET.get('q', '').strip()
    filtro = request.GET.get('treinador', '')
    consulta = filtrar_por_nome(_alunos_base().filter(usuario__is_active=True), termo)
    if filtro == 'sem':
        consulta = consulta.filter(treinador__isnull=True)
    elif filtro.isdigit():
        consulta = consulta.filter(treinador_id=int(filtro))
    return render(request, 'dashboard/vinculos.html', {
        'alunos': _ordem_nome(consulta), 'q': termo, 'filtro': filtro,
        'treinadores': Treinador.objects.select_related('usuario').order_by('usuario__first_name'),
    })


@somente_administrador
@require_http_methods(['GET', 'POST'])
def aluno_vinculo(request, pk):
    """Vincula, troca ou remove o treinador. Usa SEMPRE aluno.trocar_treinador(), que grava o histórico (RN03)."""
    aluno = get_object_or_404(Aluno.objects.select_related('usuario', 'treinador__usuario'), pk=pk)
    form = VinculoForm(request.POST or None, aluno=aluno)
    if request.method == 'POST' and form.is_valid():
        novo = form.cleaned_data['treinador']
        anterior = aluno.treinador
        try:
            aluno.trocar_treinador(novo)
        except ValueError as erro:
            messages.error(request, str(erro))
        else:
            if novo == anterior:
                messages.info(request, 'Nenhuma alteração: este já é o treinador do aluno.')
            elif novo is None:
                messages.success(request, f'Vínculo de {aluno} removido. O aluno está sem treinador.')
            else:
                messages.success(request, f'{novo} agora é o treinador de {aluno}.')
            return redirect('dashboard:aluno_vinculo', pk=aluno.pk)
    return render(request, 'dashboard/aluno_vinculo.html', {
        'aluno': aluno, 'form': form, 'vinculos': aluno.vinculos.select_related('treinador__usuario')})


# ============================================================ treinadores
def _treinadores_base():
    return Treinador.objects.select_related('usuario').annotate(
        total_alunos=Count('alunos', filter=Q(alunos__usuario__is_active=True), distinct=True))


@somente_administrador
def treinadores(request):
    termo = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')
    consulta = filtrar_por_nome(_treinadores_base(), termo)
    if status == 'ativos':
        consulta = consulta.filter(usuario__is_active=True)
    elif status == 'inativos':
        consulta = consulta.filter(usuario__is_active=False)
    return render(request, 'dashboard/treinadores.html', {
        'treinadores': _ordem_nome(consulta), 'q': termo, 'status': status})


@somente_administrador
@require_http_methods(['GET', 'POST'])
def treinador_novo(request):
    form = TreinadorForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        dados = form.cleaned_data
        try:
            treinador = contas.cadastrar_treinador(
                nome=dados['nome'], email=dados['email'], senha=dados['senha'], cref=dados['cref'],
                telefone=dados['telefone'], especialidade=dados['especialidade'])
        except IntegrityError:
            form.add_error(None, 'Já existe um cadastro com este e-mail ou CREF.')
        else:
            messages.success(request, f'Treinador {treinador} cadastrado com sucesso.')
            return redirect('dashboard:treinador_detalhe', pk=treinador.pk)
    return render(request, 'dashboard/treinador_form.html', {'form': form, 'treinador': None})


@somente_administrador
def treinador_detalhe(request, pk):
    treinador = get_object_or_404(_treinadores_base(), pk=pk)
    alunos_do_treinador = list(_ordem_nome(_alunos_base().filter(treinador=treinador)))
    for aluno in alunos_do_treinador:
        aluno.matricula_atual = matriculas_servico.matricula_atual(aluno.matriculas.all())
    return render(request, 'dashboard/treinador_detalhe.html', {
        'treinador': treinador, 'alunos': alunos_do_treinador,
        'historico': HistoricoVinculo.objects.filter(treinador=treinador).select_related('aluno__usuario')[:20],
    })


@somente_administrador
@require_http_methods(['GET', 'POST'])
def treinador_editar(request, pk):
    treinador = get_object_or_404(Treinador.objects.select_related('usuario'), pk=pk)
    form = TreinadorForm(request.POST or None, instance=treinador)
    if request.method == 'POST' and form.is_valid():
        dados = form.cleaned_data
        try:
            contas.editar_treinador(
                treinador, nome=dados['nome'], email=dados['email'], cref=dados['cref'],
                telefone=dados['telefone'], especialidade=dados['especialidade'], senha=dados['senha'])
        except IntegrityError:
            form.add_error(None, 'Já existe um cadastro com este e-mail ou CREF.')
        else:
            messages.success(request, 'Dados do treinador atualizados.')
            return redirect('dashboard:treinador_detalhe', pk=treinador.pk)
    return render(request, 'dashboard/treinador_form.html', {'form': form, 'treinador': treinador})


@somente_administrador
@require_http_methods(['GET', 'POST'])
def treinador_status(request, pk, ativo):
    treinador = get_object_or_404(Treinador.objects.select_related('usuario'), pk=pk)
    voltar = redirect('dashboard:treinador_detalhe', pk=treinador.pk)
    if request.method == 'POST':
        if treinador.usuario.is_active == ativo:
            messages.info(request, 'O treinador já estava neste estado.')
        else:
            contas.definir_ativo(treinador.usuario, ativo)
            messages.success(request, f'Treinador {treinador} {"reativado" if ativo else "inativado"}.')
        return voltar
    alunos_vinculados = treinador.alunos.filter(usuario__is_active=True).count()
    detalhes = 'O treinador volta a poder entrar no sistema.'
    if not ativo:
        detalhes = 'O treinador deixa de conseguir entrar no sistema. Os dados e o histórico são mantidos.'
        if alunos_vinculados:
            detalhes += (f' Atenção: {alunos_vinculados} aluno(s) continuam vinculados a ele. '
                         'Depois, troque o treinador deles na tela de Vínculos.')
    return render(request, 'painel/confirmar.html', {
        'titulo': 'Reativar treinador' if ativo else 'Inativar treinador',
        'pergunta': f'{"Reativar" if ativo else "Inativar"} o treinador {treinador}?',
        'detalhes': detalhes,
        'botao': 'Reativar' if ativo else 'Inativar',
        'botao_classe': 'btn-primario' if ativo else 'btn-perigo',
        'voltar': voltar.url,
    })


# ============================================================ matrículas
@somente_administrador
def matriculas(request):
    termo = request.GET.get('q', '').strip()
    situacao = request.GET.get('situacao', '')
    plano = request.GET.get('plano', '')
    consulta = Matricula.objects.select_related('aluno__usuario', 'plano')
    consulta = filtrar_por_nome(consulta, termo, prefixo='aluno__usuario__')
    consulta = matriculas_servico.filtrar_por_situacao_efetiva(consulta, situacao)
    if plano.isdigit():
        consulta = consulta.filter(plano_id=int(plano))
    contagem = matriculas_servico.contagem_por_situacao()
    return render(request, 'dashboard/matriculas.html', {
        'matriculas': consulta.order_by('-data_inicio', '-pk'),
        'q': termo, 'situacao': situacao, 'plano': plano,
        'opcoes_situacao': OPCOES_SITUACAO,
        'planos': Plano.objects.all(),  # planos vêm do banco
        'contagem': contagem,
        'total': sum(contagem.values()),
    })


@somente_administrador
@require_http_methods(['GET', 'POST'])
def matricula_nova(request):
    aluno_inicial = None
    if request.GET.get('aluno', '').isdigit():
        aluno_inicial = Aluno.objects.filter(pk=int(request.GET['aluno'])).first()
    form = MatriculaForm(request.POST or None, aluno=aluno_inicial)
    if request.method == 'POST' and form.is_valid():
        dados = form.cleaned_data
        try:
            matricula = matriculas_servico.criar_matricula(
                dados['aluno'], dados['plano'], dados['data_inicio'], dados['data_vencimento'])
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f'Matrícula de {matricula.aluno} cadastrada (vence em {matricula.data_vencimento:%d/%m/%Y}).')
            return redirect('dashboard:matriculas')
    return render(request, 'dashboard/matricula_form.html', {'form': form, 'matricula': None})


@somente_administrador
@require_http_methods(['GET', 'POST'])
def matricula_editar(request, pk):
    matricula = get_object_or_404(Matricula.objects.select_related('aluno__usuario', 'plano'), pk=pk)
    if matricula.situacao == S.CANCELADA:
        messages.error(request, 'Matrícula cancelada não pode ser editada.')
        return redirect('dashboard:matriculas')
    form = MatriculaForm(request.POST or None, instance=matricula)
    if request.method == 'POST' and form.is_valid():
        dados = form.cleaned_data
        try:
            matriculas_servico.editar_matricula(matricula, dados['plano'], dados['data_inicio'], dados['data_vencimento'])
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, 'Matrícula atualizada.')
            return redirect('dashboard:matriculas')
    return render(request, 'dashboard/matricula_form.html', {'form': form, 'matricula': matricula})


@somente_administrador
@require_http_methods(['GET', 'POST'])
def matricula_renovar(request, pk):
    matricula = get_object_or_404(Matricula.objects.select_related('aluno__usuario', 'plano'), pk=pk)
    form = RenovacaoForm(request.POST or None, matricula=matricula)
    if request.method == 'POST' and form.is_valid():
        try:
            nova = matriculas_servico.renovar_matricula(matricula, form.cleaned_data['plano'])
        except ValidationError as erro:
            _erro_de_validacao(request, erro)
            return redirect('dashboard:matriculas')
        messages.success(request, f'Matrícula renovada: de {nova.data_inicio:%d/%m/%Y} até {nova.data_vencimento:%d/%m/%Y}.')
        return redirect('dashboard:matriculas')
    return render(request, 'dashboard/matricula_renovar.html', {'form': form, 'matricula': matricula})


_ACOES_MATRICULA = {
    'trancar': (matriculas_servico.trancar_matricula, 'Trancar matrícula', 'trancada',
                'O aluno perde o acesso ao sistema enquanto a matrícula estiver trancada. Você pode reativá-la depois.'),
    'cancelar': (matriculas_servico.cancelar_matricula, 'Cancelar matrícula', 'cancelada',
                 'O aluno perde o acesso ao sistema. A matrícula fica no histórico e não pode ser reativada '
                 '(para voltar, cadastre uma nova).'),
    'reativar': (matriculas_servico.reativar_matricula, 'Reativar matrícula', 'reativada',
                 'A matrícula volta a ficar ativa e o aluno recupera o acesso.'),
}


@somente_administrador
@require_http_methods(['GET', 'POST'])
def matricula_acao(request, pk, acao):
    """Trancar, cancelar ou reativar, sempre com confirmação. Nada é excluído."""
    matricula = get_object_or_404(Matricula.objects.select_related('aluno__usuario', 'plano'), pk=pk)
    funcao, titulo, passado, detalhes = _ACOES_MATRICULA[acao]
    if request.method == 'POST':
        try:
            funcao(matricula)
        except ValidationError as erro:
            _erro_de_validacao(request, erro)
        else:
            messages.success(request, f'Matrícula de {matricula.aluno} {passado}.')
        return redirect('dashboard:matriculas')
    return render(request, 'painel/confirmar.html', {
        'titulo': titulo,
        'pergunta': f'{titulo.split()[0]} a matrícula de {matricula.aluno} ({matricula.plano.nome})?',
        'detalhes': detalhes,
        'botao': titulo.split()[0],
        'botao_classe': 'btn-primario' if acao == 'reativar' else 'btn-perigo',
        'voltar': redirect('dashboard:matriculas').url,
    })


# ============================================================ avisos e relatórios
@somente_administrador
def avisos(request):
    a_vencer, vencidas = avisos_matricula.avisos_de_matricula()
    alunos_ativos = Aluno.objects.filter(usuario__is_active=True)
    fichas_vencidas, fichas_a_vencer = avisos_ficha.classificar(avisos_ficha.fichas_ativas(alunos_ativos))
    return render(request, 'dashboard/avisos.html', {
        'matriculas_a_vencer': a_vencer,
        'matriculas_vencidas': vencidas,
        'sem_treinador': _ordem_nome(alunos_ativos.filter(treinador__isnull=True).select_related('usuario')),
        'fichas_vencidas': fichas_vencidas,
        'fichas_a_vencer': fichas_a_vencer,
        'dias_aviso': avisos_matricula.DIAS_AVISO,
    })


@somente_administrador
def relatorios(request):
    form = FiltroRelatorioForm(request.GET or None)
    inicio, fim = consultas_relatorio.periodo_padrao()
    dias = 30
    if request.GET and form.is_valid():
        inicio = form.cleaned_data['inicio'] or inicio
        fim = form.cleaned_data['fim'] or fim
        dias = int(form.cleaned_data['dias'] or dias)
    elif request.GET:
        messages.error(request, 'Confira os filtros do relatório.')
    treinadores, sem_treinador = consultas_relatorio.alunos_por_treinador()
    return render(request, 'dashboard/relatorios.html', {
        'form': form, 'inicio': inicio, 'fim': fim, 'dias': dias,
        'alunos': consultas_relatorio.alunos_ativos_e_inativos(),
        'a_vencer': consultas_relatorio.matriculas_a_vencer(dias),
        'frequencia': consultas_relatorio.frequencia_geral(inicio, fim),
        'treinadores': treinadores, 'sem_treinador': sem_treinador,
    })


# ============================================================ módulos fora do escopo desta versão
def _pagina_em_preparo(request, titulo, descricao):
    """Página informativa para módulos sem requisitos nem models (nada de números inventados)."""
    return render(request, 'dashboard/pagina.html', {'titulo': titulo, 'descricao': descricao})


@somente_administrador
def financeiro(request):
    """Valores contratados nos planos das matrículas (o sistema não registra pagamentos)."""
    return render(request, 'dashboard/financeiro.html', resumos.resumo_financeiro())


@somente_administrador
def treinos(request):
    """Consulta das fichas de todos os alunos. Quem monta e edita as fichas é o treinador."""
    dados = resumos.resumo_treinos(
        termo=request.GET.get('q', '').strip(),
        situacao=request.GET.get('situacao', 'todas'),
        validade=request.GET.get('validade', ''))
    return render(request, 'dashboard/treinos.html', dados)


@somente_administrador
def configuracoes(request):
    """Resumo do que o administrador mantém (planos e catálogo), com atalhos para o Django Admin."""
    return render(request, 'dashboard/configuracoes.html', resumos.resumo_configuracoes())

# ============================================================ planos (RF16)

@somente_administrador
def planos(request):
    """Lista os planos cadastrados, permitindo filtrar por nome e situação."""
    consulta = request.GET.get('q', '').strip()
    situacao = request.GET.get('status', 'todos')

    lista = Plano.objects.all().order_by('nome')

    if consulta:
        lista = lista.filter(nome__icontains=consulta)

    if situacao == 'ativos':
        lista = lista.filter(ativo=True)
    elif situacao == 'inativos':
        lista = lista.filter(ativo=False)

    return render(request, 'dashboard/planos.html', {
        'planos': lista,
        'q': consulta,
        'status': situacao,
        'total_planos': Plano.objects.count(),
        'total_ativos': Plano.objects.filter(ativo=True).count(),
        'total_inativos': Plano.objects.filter(ativo=False).count(),
    })


@somente_administrador
@require_http_methods(['GET', 'POST'])
def plano_novo(request):
    """Cadastra um novo plano."""
    form = PlanoForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        plano = form.save()
        messages.success(request, f'Plano "{plano.nome}" cadastrado com sucesso.')
        return redirect('dashboard:planos')

    return render(request, 'dashboard/plano_form.html', {
        'form': form,
        'titulo': 'Cadastrar plano',
    })


@somente_administrador
@require_http_methods(['GET', 'POST'])
def plano_editar(request, pk):
    """Edita os dados de um plano existente."""
    plano = get_object_or_404(Plano, pk=pk)
    form = PlanoForm(request.POST or None, instance=plano)

    if request.method == 'POST' and form.is_valid():
        plano = form.save()
        messages.success(request, f'Plano "{plano.nome}" atualizado com sucesso.')
        return redirect('dashboard:planos')

    return render(request, 'dashboard/plano_form.html', {
        'form': form,
        'plano': plano,
        'titulo': 'Editar plano',
    })


@somente_administrador
@require_http_methods(['GET', 'POST'])
def plano_status(request, pk, ativo):
    """Ativa ou inativa um plano sem apagar seu histórico."""
    plano = get_object_or_404(Plano, pk=pk)

    if request.method == 'POST':
        if plano.ativo == ativo:
            messages.info(request, 'O plano já estava nesta situação.')
        else:
            plano.ativo = ativo
            plano.save(update_fields=['ativo'])
            situacao = 'ativado' if ativo else 'inativado'
            messages.success(request, f'Plano "{plano.nome}" {situacao} com sucesso.')

        return redirect('dashboard:planos')

    return render(request, 'painel/confirmar.html', {
        'titulo': 'Ativar plano' if ativo else 'Inativar plano',
        'pergunta': f'{"Ativar" if ativo else "Inativar"} o plano "{plano.nome}"?',
        'detalhes': (
            'O plano ficará disponível para novas matrículas.'
            if ativo else
            'O plano deixará de aparecer como opção para novas matrículas. '
            'As matrículas já existentes serão preservadas.'
        ),
        'botao': 'Ativar' if ativo else 'Inativar',
        'botao_classe': 'btn-primario' if ativo else 'btn-perigo',
        'voltar': redirect('dashboard:planos').url,
    })

# ============================================================
# Exercicios (RF19)
# ============================================================

@somente_administrador
def exercicios(request):
    """Lista e filtra os exercicios do catalogo."""
    consulta = request.GET.get('q', '').strip()
    grupo_id = request.GET.get('grupo', '')
    situacao = request.GET.get('status', 'todos')

    lista = Exercicio.objects.select_related('grupo_muscular').all()

    if consulta:
        lista = lista.filter(nome__icontains=consulta)

    if grupo_id:
        lista = lista.filter(grupo_muscular_id=grupo_id)

    if situacao == 'ativos':
        lista = lista.filter(ativo=True)
    elif situacao == 'inativos':
        lista = lista.filter(ativo=False)

    return render(request, 'dashboard/exercicios.html', {
        'exercicios': lista,
        'grupos': GrupoMuscular.objects.all().order_by('nome'),
        'q': consulta,
        'grupo_selecionado': grupo_id,
        'status': situacao,
        'total_exercicios': Exercicio.objects.count(),
        'total_ativos': Exercicio.objects.filter(ativo=True).count(),
        'total_inativos': Exercicio.objects.filter(ativo=False).count(),
    })


@somente_administrador
@require_http_methods(['GET', 'POST'])
def exercicio_novo(request):
    """Cadastra um exercicio no catalogo."""
    form = ExercicioForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        exercicio = form.save()
        messages.success(
            request,
            f'Exerc\u00edcio "{exercicio.nome}" cadastrado com sucesso.'
        )
        return redirect('dashboard:exercicios')

    return render(request, 'dashboard/exercicio_form.html', {
        'form': form,
        'titulo': 'Cadastrar exerc\u00edcio',
    })


@somente_administrador
@require_http_methods(['GET', 'POST'])
def exercicio_editar(request, pk):
    """Edita um exercicio existente."""
    exercicio = get_object_or_404(Exercicio, pk=pk)
    form = ExercicioForm(request.POST or None, instance=exercicio)

    if request.method == 'POST' and form.is_valid():
        exercicio = form.save()
        messages.success(
            request,
            f'Exerc\u00edcio "{exercicio.nome}" atualizado com sucesso.'
        )
        return redirect('dashboard:exercicios')

    return render(request, 'dashboard/exercicio_form.html', {
        'form': form,
        'exercicio': exercicio,
        'titulo': 'Editar exerc\u00edcio',
    })


@somente_administrador
@require_http_methods(['GET', 'POST'])
def exercicio_status(request, pk, ativo):
    """Ativa ou inativa um exercicio sem apagar seu historico."""
    exercicio = get_object_or_404(Exercicio, pk=pk)

    if request.method == 'POST':
        if exercicio.ativo == ativo:
            messages.info(request, 'O exercicio ja estava nesta situacao.')
        else:
            exercicio.ativo = ativo
            exercicio.save(update_fields=['ativo'])
            situacao = 'ativado' if ativo else 'inativado'
            messages.success(
                request,
                f'Exerc\u00edcio "{exercicio.nome}" {situacao} com sucesso.'
            )

        return redirect('dashboard:exercicios')

    return render(request, 'painel/confirmar.html', {
        'titulo': 'Ativar exercicio' if ativo else 'Inativar exercicio',
        'pergunta': (
            f'{"Ativar" if ativo else "Inativar"} '
            f'o exercicio "{exercicio.nome}"?'
        ),
        'detalhes': (
            'O exercicio ficara disponivel para novas fichas de treino.'
            if ativo else
            'O exercicio deixara de aparecer como opcao para novas fichas. '
            'As fichas existentes serao preservadas.'
        ),
        'botao': 'Ativar' if ativo else 'Inativar',
        'botao_classe': 'btn-primario' if ativo else 'btn-perigo',
        'voltar': redirect('dashboard:exercicios').url,
    })
