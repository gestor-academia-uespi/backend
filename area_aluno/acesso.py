"""Controle de acesso do aluno (RN01): sem matrícula vigente, só a página de bloqueio."""

from functools import wraps

from django.shortcuts import redirect

from accounts.escopo import aluno_do_usuario
from accounts.models import Usuario
from accounts.permissions import perfil_required


def aluno_com_matricula(view):
    """Libera a view só para ALUNO com matrícula vigente. Feito na view (servidor), então digitar a
    URL direto não contorna o bloqueio. A view recebe request.aluno."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        aluno = aluno_do_usuario(request.user)
        if not aluno.tem_matricula_vigente():
            return redirect('area_aluno:bloqueado')
        request.aluno = aluno
        return view(request, *args, **kwargs)

    return perfil_required(Usuario.Perfil.ALUNO)(wrapper)
