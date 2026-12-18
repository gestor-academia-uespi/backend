from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .acesso import destino_apos_login, url_inicial
from .forms import LoginForm
from .lgpd import TERMO_VERSAO


@require_http_methods(['GET', 'POST'])
def entrar(request):
    """Login por e-mail e senha. Quem já está logado vai direto para o seu painel."""
    if request.user.is_authenticated:
        return redirect(url_inicial(request.user))

    proximo = request.POST.get('next') or request.GET.get('next', '')
    form = LoginForm(request.POST or None, requisicao=request)
    if request.method == 'POST' and form.is_valid():
        login(request, form.usuario)
        return redirect(destino_apos_login(request, form.usuario, proximo))
    return render(request, 'accounts/entrar.html', {'form': form, 'proximo': proximo})


@require_http_methods(['GET', 'POST'])
def sair(request):
    """Encerra a sessão. Só o POST desloga (evita sair por link ou imagem de terceiros)."""
    if request.method == 'POST':
        logout(request)
        messages.success(request, 'Você saiu do sistema.')
        return redirect('accounts:entrar')
    return redirect('accounts:home')


@login_required
def inicio(request):
    """Leva o usuário logado para o painel do seu perfil."""
    return redirect(url_inicial(request.user))


def home(request):
    """Rota '/': abre direto o login. Quem já está logado vai para o painel do seu perfil
    (o redirecionamento é feito pela própria view entrar, sem duplicar código)."""
    return entrar(request)


def termo_lgpd(request):
    """Página pública com o texto completo do termo de consentimento LGPD (RNF03)."""
    return render(request, 'accounts/termo_lgpd.html', {'versao': TERMO_VERSAO})
