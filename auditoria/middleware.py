from contextvars import ContextVar

# Guarda a requisição em andamento para os sinais saberem QUEM está fazendo a operação.
# ContextVar é isolado por requisição/thread, então usuários simultâneos nunca se misturam.
requisicao_atual = ContextVar('auditoria_requisicao', default=None)


class AuditoriaMiddleware:
    """Disponibiliza a requisição (e portanto request.user) para a auditoria. Deve vir DEPOIS do
    AuthenticationMiddleware."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = requisicao_atual.set(request)
        try:
            return self.get_response(request)
        finally:
            requisicao_atual.reset(token)
