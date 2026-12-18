from django.core.management.base import BaseCommand, CommandError
from django.test import Client

from accounts.models import Usuario
from area_aluno.desempenho import medir_treino_do_dia


class Command(BaseCommand):
    help = 'Mede o tempo de resposta do treino do dia de um aluno (RNF05, limite de 2 s).'

    def add_arguments(self, parser):
        parser.add_argument('--email', default='ana@demo.academia.local', help='e-mail do aluno (padrão: aluno da demonstração)')
        parser.add_argument('--repeticoes', type=int, default=30)

    def handle(self, *args, **opcoes):
        try:
            usuario = Usuario.objects.get(email=opcoes['email'], perfil=Usuario.Perfil.ALUNO)
        except Usuario.DoesNotExist:
            raise CommandError('Aluno não encontrado. Rode antes: python manage.py criar_dados_demo')
        client = Client(HTTP_HOST='localhost')
        client.force_login(usuario)
        r = medir_treino_do_dia(client, opcoes['repeticoes'])
        self.stdout.write(
            f"Treino do dia ({r['repeticoes']} requisições): mínimo {r['minimo']*1000:.0f} ms | média {r['media']*1000:.0f} ms | "
            f"p95 {r['p95']*1000:.0f} ms | máximo {r['maximo']*1000:.0f} ms | página {r['tamanho_kb']:.1f} KB")
        ok = r['p95'] <= r['limite']
        self.stdout.write(self.style.SUCCESS('RNF05 atendido (p95 até 2 s no servidor).') if ok
                          else self.style.ERROR('RNF05 NÃO atendido: p95 acima de 2 s.'))
