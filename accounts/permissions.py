from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def perfil_required(*perfis):
    """Restringe uma view aos usuários de determinados perfis.

    Uso:
        @perfil_required(Usuario.Perfil.TREINADOR)
        def lista_alunos(request): ...

        @perfil_required(Usuario.Perfil.TREINADOR, Usuario.Perfil.ADMIN)
        def presenca(request): ...

    Comportamento (verificado sempre no servidor, não só escondendo botões):
      - não autenticado  -> redireciona para o login (LOGIN_URL), guardando a página pedida;
      - perfil não permitido -> erro 403 (acesso negado);
      - perfil permitido -> executa a view normalmente.
    """

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if request.user.perfil not in perfis:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
