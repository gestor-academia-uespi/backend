"""Painel do administrador (interface "Impulse Fit").

Por enquanto as páginas exibem os dados de demonstração do protótipo visual. A ligação com o
banco de dados deve ser feita view por view (veja docs/INTEGRACAO_FRONTEND.md). Todas as telas
são restritas ao perfil Administrador, verificado no servidor.
"""

from django.shortcuts import render

from accounts.models import Usuario
from accounts.permissions import perfil_required

somente_administrador = perfil_required(Usuario.Perfil.ADMIN)


@somente_administrador
def inicio(request):
    return render(request, 'dashboard/index.html')


@somente_administrador
def alunos(request):
    return render(request, 'dashboard/alunos.html')


@somente_administrador
def matriculas(request):
    return render(request, 'dashboard/matriculas.html')


def _pagina_em_preparo(request, titulo):
    """Página padrão "em preparação" do protótipo, para os módulos ainda sem tela."""
    return render(request, 'dashboard/pagina.html', {'titulo': titulo})


@somente_administrador
def financeiro(request):
    return _pagina_em_preparo(request, 'Financeiro')


@somente_administrador
def treinos(request):
    return _pagina_em_preparo(request, 'Treinos')


@somente_administrador
def produtos(request):
    return _pagina_em_preparo(request, 'Produtos')


@somente_administrador
def relatorios(request):
    return _pagina_em_preparo(request, 'Relatórios')


@somente_administrador
def configuracoes(request):
    return _pagina_em_preparo(request, 'Configurações')
