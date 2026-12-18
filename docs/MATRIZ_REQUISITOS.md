# Matriz de requisitos — Impulse Fit

Referência: [Documento de Requisitos](Documento%20de%20Requisitos%20—%20Sistema%20de%20Gestão%20de%20Academia.md).

**Requisito técnico:** o uso de **Django Templates** (Views e Forms tradicionais, sem API REST) foi **autorizado pelo professor**.

Situação: **Implementado** · **Não implementado** (declarado). Todas as rotas abaixo são relativas ao servidor local (`http://127.0.0.1:8000`).

## Regras de negócio

| ID | Situação | Onde está |
|---|---|---|
| RN01 | Implementado | `/aluno/acesso-bloqueado/` (decorator `aluno_com_matricula` em todas as telas do aluno) |
| RN02 | Implementado | `/painel/matriculas/<id>/renovar/` restabelece o acesso automaticamente |
| RN03 | Implementado | `/painel/vinculos/`, `/painel/alunos/<id>/vinculo/` (`Aluno.trocar_treinador`, histórico em `HistoricoVinculo`) |
| RN04 | Implementado | `/treinador/fichas/` (só o treinador responsável); aluno apenas consulta |
| RN05 | Implementado | `/treinador/frequencia/` e `/painel/frequencia/`; serviço único `frequencia.servicos.registrar_presencas` + restrição única aluno/dia no banco |
| RN06 | Implementado | campos `data_inicio` e `data_validade` da ficha, em `/treinador/fichas/<id>/` |
| RN07 | Implementado | `/treinador/avisos/`, `/aluno/` (aviso a 7 dias) |
| RN08 | Implementado | `/treinador/fichas/<id>/renovar/`, `/aluno/historico/` |
| RN09 | Implementado | exercícios da ficha vêm só do catálogo ativo (`/treinador/fichas/aluno/<id>/nova/`) |
| RN10 | Implementado | `/painel/exercicios/<id>/inativar/` (exercício em uso é inativado, nunca excluído) |
| RN11 | Implementado | `/treinador/alunos/` (consulta sempre filtrada pelo treinador logado) |

## Requisitos funcionais

| ID | Perfil | Situação | Rota |
|---|---|---|---|
| RF01 | Todos | Implementado | `/entrar/`, `/sair/`, `/senha/recuperar/`, `/senha/alterar/` |
| RF02 | Aluno | Implementado | `/aluno/` |
| RF03 | Aluno | Implementado | `/aluno/` (treino do dia), `/aluno/ficha/` |
| RF04 | Aluno | Implementado | `/aluno/ficha/` |
| RF05 | Aluno | Implementado | `/aluno/historico/`, `/aluno/fichas/<id>/` |
| RF06 | Aluno | Implementado | `/aluno/` (aviso de ficha a vencer) |
| RF07 | Treinador | Implementado | `/treinador/alunos/` |
| RF08 | Treinador | Implementado | `/treinador/fichas/aluno/<id>/nova/` |
| RF09 | Treinador | Implementado | `/treinador/fichas/<id>/editar/` |
| RF10 | Treinador | Implementado | `/treinador/fichas/<id>/renovar/` |
| RF11 | Treinador | Implementado | `/treinador/frequencia/` |
| RF12 | Treinador | Implementado | `/treinador/frequencia/historico/` |
| RF13 | Treinador | Implementado | `/treinador/avisos/` |
| RF14 | Admin | Implementado | `/painel/alunos/` (+ `novo/`, `<id>/editar/`, `<id>/inativar/`) |
| RF15 | Admin | Implementado | `/painel/treinadores/` (+ `novo/`, `<id>/editar/`, `<id>/inativar/`) |
| RF16 | Admin | Implementado | `/painel/planos/` (+ `novo/`, `<id>/editar/`, `<id>/inativar/`, `<id>/reativar/`) |
| RF17 | Admin | Implementado | `/painel/matriculas/` (+ `nova/`, `renovar/`, `trancar/`, `cancelar/`, `reativar/`) |
| RF18 | Admin | Implementado | `/painel/vinculos/`, `/painel/alunos/<id>/vinculo/` |
| RF19 | Admin | Implementado | `/painel/exercicios/` (+ `novo/`, `<id>/editar/`, `<id>/inativar/`, `<id>/reativar/`) |
| RF20 | Admin | Implementado | `/painel/frequencia/` (aluno, data e hora; sem duplicar no dia) |
| RF21 | Admin | Implementado | `/painel/relatorios/`, `/painel/avisos/` |

## Requisitos não funcionais

| ID | Situação | Evidência |
|---|---|---|
| RNF01 | Implementado | layout responsivo (CSS em `static/`), telas do aluno em `/aluno/` |
| RNF02 | Implementado | decorator `perfil_required` em todas as views; senhas com hash do Django |
| RNF03 | Implementado | termo versão 1.0 no cadastro do aluno (`/painel/alunos/novo/`) e público em `/termo-lgpd/`; cada aceite ou revogação grava data e hora, versão, hash do texto e responsável (`ConsentimentoLGPD`, imutável); aluno vê o seu em `/aluno/dados/`. Testes: `accounts/test_lgpd.py` |
| RNF04 | Implementado | trilha imutável (`auditoria.RegistroAuditoria`) de matrículas, vínculos com treinador, fichas (dias, exercícios e grupos musculares) e frequência, com responsável, data e hora, valores antes e depois. Consulta em `/painel/auditoria/` (só administrador). Testes: `auditoria/tests.py` |
| RNF05 | Implementado e medido | ver medição abaixo |
| RNF06 | **Não implementado** | O backup diário do banco **não foi implementado** nesta entrega (declarado como opcional pelo professor). Sugestão futura: tarefa agendada copiando `db.sqlite3` ou `dumpdata` diário |

### Medição do RNF05 (treino do dia em até 2 s)

Comando: `python manage.py medir_treino_do_dia` (30 requisições a `/aluno/` com o aluno de demonstração) e teste automatizado `area_aluno/test_desempenho.py`, que usa uma ficha grande (7 dias × 10 exercícios) e exige p95 ≤ 2 s.

| Cenário | Média | p95 | Máximo | Página |
|---|---|---|---|---|
| Aluno de demonstração (`ana`), servidor local | 10 ms | 12 ms | 13 ms | 4,2 KB |
| Ficha grande no teste automatizado (70 exercícios) | 14 ms | 62 ms | 62 ms | 6,8 KB |

Medido em 18/12/2026, sandbox de desenvolvimento, SQLite, tempo do servidor (banco + template). O tempo de rede 4G não entra na medição, mas a página tem poucos KB e não carrega bibliotecas de frontend, portanto o limite de 2 s tem ampla margem. **Refaçam a medição na máquina do grupo** antes da entrega e atualizem a tabela se os números forem diferentes.
