"""Medição do tempo de resposta do treino do dia (RNF05: carregar em até 2 s).

Mede o tempo do SERVIDOR para montar a página /aluno/ (a requisição inteira, com banco e template).
O tempo de rede 4G não entra na conta: ele depende da conexão de quem acessa. A página é HTML simples,
sem bibliotecas de frontend, então o peso transferido é pequeno (veja 'tamanho_kb' no resultado).
"""

import statistics
import time

from django.urls import reverse

LIMITE_SEGUNDOS = 2.0


def medir_treino_do_dia(client, repeticoes=30):
    """Faz 'repeticoes' requisições do treino do dia com um client já logado como aluno.

    A primeira (que aquece cache de templates e conexões) é descartada. Devolve um dicionário
    com mínimo, média, p95 e máximo em segundos, mais o tamanho da página."""
    url = reverse('area_aluno:inicio')
    client.get(url)  # aquecimento
    tempos, tamanho = [], 0
    for _ in range(repeticoes):
        inicio = time.perf_counter()
        resposta = client.get(url)
        tempos.append(time.perf_counter() - inicio)
        if resposta.status_code != 200:
            raise RuntimeError(f'O treino do dia respondeu {resposta.status_code}; o aluno precisa de matrícula vigente.')
        tamanho = len(resposta.content)
    tempos.sort()
    return {
        'repeticoes': repeticoes,
        'minimo': tempos[0],
        'media': statistics.mean(tempos),
        'p95': tempos[min(len(tempos) - 1, int(len(tempos) * 0.95))],
        'maximo': tempos[-1],
        'tamanho_kb': tamanho / 1024,
        'limite': LIMITE_SEGUNDOS,
    }
