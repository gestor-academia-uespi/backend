# Gestão de Academia

Sistema web para gerenciamento de personal trainers e alunos de academias, desenvolvido em
Python e Django para a disciplina de Programação Web (Ciência da Computação). Permite que
treinadores cadastrem alunos, montem fichas de treino por dia da semana e acompanhem presença
e matrículas, enquanto os alunos consultam seu próprio treino.

Projeto construído a partir da base disponibilizada pelo professor (models, migrations e
painel administrativo), mantendo sua estrutura original.

## Como rodar

```bash
python -m venv venv
venv\Scripts\activate              # Windows (Linux/macOS: source venv/bin/activate)
pip install -r requirements.txt

python manage.py migrate
python manage.py criar_dados_demo  # dados fictícios (opcional; só com DEBUG=True)
python manage.py runserver
```

Para rodar os testes automatizados:

```bash
python manage.py test
```

### Dados de demonstração

O comando `criar_dados_demo` cria usuários e cenários fictícios para testar o sistema, e pode
ser executado quantas vezes quiser sem duplicar nada nem sobrescrever o que já foi alterado
pela interface ou pelo admin. Para reaplicar as datas originais dos cenários (matrículas e
validade das fichas), use `python manage.py criar_dados_demo --redefinir-cenarios`.

Senha de todos os usuários fictícios: `demo12345` (e-mails em `@demo.academia.local`).

| Usuário | Perfil | Cenário |
|---|---|---|
| `admin` | Administrador | acessa `/admin/` |
| `carlos`, `juliana` | Treinador | cada um com seus alunos |
| `ana` | Aluno | matrícula vigente, ficha completa com 3 dias de treino |
| `bruno` | Aluno | matrícula e ficha vencendo em 5 dias |
| `carla` | Aluno | matrícula vencida (acesso bloqueado); já teve outro treinador |
| `diego` | Aluno | matrícula vigente, ficha vencida |
| `elisa` | Aluno | matrícula trancada, sem ficha |
| `fabio` | Aluno | recém-cadastrado, sem treinador e sem matrícula |

## Tecnologias

Python, Django 5.2, SQLite, HTML5, CSS3 e JavaScript quando necessário. Sem bibliotecas de
frontend. O sistema é feito com Templates, Views e Forms tradicionais do Django (uso autorizado
pelo professor).

## Perfis de usuário

- **Aluno:** consulta seus dados, seu treinador, sua ficha de treino por dia da semana e sua
  frequência. Acesso condicionado a ter matrícula vigente.
- **Treinador:** cadastra e gerencia seus próprios alunos, cria e edita fichas de treino,
  registra presença.
- **Administrador:** cadastra alunos e treinadores, gerencia planos, matrículas, vínculos, o
  catálogo de exercícios e a presença de qualquer aluno, e consulta a auditoria. Tudo tem tela
  própria no painel `/painel/`; o `/admin/` do Django fica como apoio técnico.

## Como entrar

Depois de `migrate` e `criar_dados_demo`, abra `http://127.0.0.1:8000/entrar/` e entre com e-mail e
senha (veja os usuários de demonstração acima). Cada perfil cai no seu painel. Para recuperar a
senha use "Esqueci minha senha": em desenvolvimento o e-mail aparece no terminal do `runserver`.

## Funcionalidades e rotas

| Perfil | Rota | O que faz |
|---|---|---|
| Todos | `/entrar/`, `/sair/` (POST), `/inicio/` | login por e-mail, logout, redirecionamento por perfil |
| Todos | `/senha/recuperar/`, `/senha/alterar/` | recuperação por e-mail e troca de senha |
| Administrador | `/painel/` | dashboard com dados reais (alunos, vigentes, treinadores, matrículas por situação, atividades) |
| Administrador | `/painel/alunos/` (+ `novo/`, `<id>/`, `<id>/editar/`, `<id>/inativar/`, `<id>/vinculo/`) | cadastro, edição, inativação, histórico e vínculo com treinador |
| Administrador | `/painel/treinadores/` (+ `novo/`, `<id>/`, `editar/`, `inativar/`) | cadastro e gestão de treinadores (CREF validado) |
| Administrador | `/painel/vinculos/` | vincular, trocar ou remover o treinador de um aluno |
| Administrador | `/painel/matriculas/` (+ `nova/`, `editar/`, `renovar/`, `trancar/`, `cancelar/`, `reativar/`) | matrículas com filtros |
| Administrador | `/painel/planos/` (+ `novo/`, `<id>/editar/`, `<id>/inativar/`, `<id>/reativar/`) | RF16: planos com filtro por nome e situação |
| Administrador | `/painel/exercicios/` (+ `novo/`, `<id>/editar/`, `<id>/inativar/`, `<id>/reativar/`) | RF19: catálogo com grupo muscular, execução e link de mídia |
| Administrador | `/painel/frequencia/` | RF20 e RN05: registrar presença de qualquer aluno, com data e hora, sem duplicar no dia |
| Administrador | `/painel/auditoria/` | RNF04: consulta da trilha de auditoria, com filtros (somente leitura) |
| Administrador | `/painel/avisos/`, `/painel/relatorios/` | avisos e relatórios do RF21 |
| Administrador | `/admin/` | apoio técnico (grupos musculares, usuários); auditoria e consentimentos são somente leitura |
| Público | `/termo-lgpd/` | texto do termo de consentimento LGPD (RNF03) |
| Treinador | `/treinador/`, `/treinador/alunos/`, `/treinador/avisos/` | dashboard, seus alunos (RF07) e avisos de ficha |
| Treinador | `/treinador/fichas/` (+ `aluno/<id>/nova/`, `<id>/`, `<id>/editar/`, `<id>/renovar/`) | montar, editar e renovar fichas por dia da semana |
| Treinador | `/treinador/frequencia/` e `/treinador/frequencia/historico/` | presença em lote e histórico por período |
| Aluno | `/aluno/`, `/aluno/ficha/`, `/aluno/historico/`, `/aluno/dados/` | treino do dia, ficha completa, frequência e fichas anteriores, dados |
| Aluno | `/aluno/acesso-bloqueado/` | única página liberada sem matrícula vigente (RN01) |

No menu do administrador, **Treinos** (consulta das fichas de todos os alunos), **Financeiro** (valores
contratados nos planos das matrículas, não são pagamentos recebidos) e **Configurações** (planos, catálogo
e parâmetros) usam dados que já existem no banco. **Produtos** continua informativo: não há requisitos nem
model para ele, e o sistema não mostra números inventados.

## Principais regras de negócio implementadas nas telas

- Acesso por perfil verificado no servidor; treinador só alcança alunos vinculados a ele (busca sempre
  pelo dono, nunca só pelo id); aluno só vê os próprios dados.
- RN01: aluno sem matrícula vigente (vencida, trancada, cancelada ou inexistente) é redirecionado para a
  página de bloqueio em todas as telas. Renovar a matrícula restabelece o acesso.
- Matrículas nunca são excluídas: trancar, cancelar (definitivo), reativar (só trancadas) e renovar
  (cria a matrícula seguinte, começando no dia após o vencimento). `VENCIDA` é calculada pela data.
- Alunos e treinadores nunca são excluídos: inativação por `usuario.is_active`.
- Cadastro cria `Usuario` e `Aluno`/`Treinador` na mesma transação; CPF e CREF validados e únicos; consentimento
  LGPD obrigatório no cadastro do aluno.
- Troca de treinador sempre por `aluno.trocar_treinador()` (grava o histórico).
- Ficha: só exercícios ativos do catálogo; uma ficha ativa por aluno; renovar copia a ficha anterior e a move
  para o histórico na mesma transação (validade padrão de 45 dias, editável).
- Frequência: uma presença por aluno por dia, só para alunos do treinador e com matrícula vigente na data.
- Avisos: ficha a 7 dias do vencimento (ou vencida), matrícula a 7 dias do vencimento (ou vencida), aluno sem
  treinador (admin) e aluno sem ficha (treinador).

## Testes

```bash
python manage.py check
python manage.py makemigrations --check
python manage.py test        # suíte completa (inclui LGPD, auditoria e desempenho)
python manage.py medir_treino_do_dia   # RNF05: tempo do treino do dia (precisa de criar_dados_demo)
```

## Configuração para publicação

Por padrão o projeto roda em modo de desenvolvimento. Para configurar, copie `.env.example` para `.env`
(na raiz, ao lado do `manage.py`) e ajuste os valores; o `.env` não é versionado. Para publicar, defina as
variáveis (no `.env` ou no ambiente):
`DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY=<chave longa e secreta>`, `DJANGO_ALLOWED_HOSTS=seu.dominio` e, para enviar
e-mails de verdade, `DJANGO_EMAIL_BACKEND` e as configurações de SMTP. Com `DJANGO_DEBUG=0` sem chave secreta o
sistema se recusa a iniciar. Nunca versione senhas ou chaves.

## Estrutura do projeto

```
config/        configurações do projeto e rotas principais
accounts/      Usuario, Treinador, Aluno, HistoricoVinculo; login e permissões
treinos/       GrupoMuscular, Exercicio (catálogo), FichaTreino, DiaTreino, ItemTreino
planos/        Plano, Matricula
frequencia/    Frequencia
auditoria/     trilha de auditoria (RNF04): model, sinais, middleware e tela de consulta
dashboard/     painel do administrador (frontend Impulse Fit): views, formulários, relatórios
area_treinador/ painel do treinador: dashboard, alunos e avisos
area_aluno/    painel do aluno: treino do dia, ficha, histórico e bloqueio RN01
templates/     globais (base, erros), painel/ (layout e componentes), registration/ e pastas por área
static/        CSS e JavaScript globais, static/dashboard/ (painéis) e static/treinos/ (montagem da ficha)
docs/          requisitos do professor, matriz de requisitos e guia da estrutura do backend
```

Para a modelagem completa do banco, os relacionamentos entre os apps e o que cada método e
cada regra de negócio já garante, veja **[docs/ESTRUTURA_BACKEND.md](docs/ESTRUTURA_BACKEND.md)**.

## Divisão do trabalho

O desenvolvimento está organizado em fases incrementais. Dentro do grupo, a responsabilidade
por este autor está restrita à estrutura do backend (configuração do projeto, banco de dados,
Models, relacionamentos, migrations, painel administrativo e integridade dos dados). Telas,
formulários, views, URLs de funcionalidades, login/logout e relatórios ficam a cargo da colega
responsável pela interface e pelas funcionalidades de gestão.

## Andamento

- [x] **Fase 0 — Alicerce do projeto:** configuração de templates e arquivos estáticos,
      página inicial pública, decorator de controle de acesso por perfil (`perfil_required`),
      páginas de erro (403 e 404), identidade visual responsiva.
- [x] **Fase 1 — Estrutura do backend:**
  - Modelagem de grupos musculares (`GrupoMuscular`), substituindo o campo de texto livre do
    catálogo de exercícios, com migration que preserva os exercícios já cadastrados.
  - Regra de um único vínculo aberto por aluno entre treinador e aluno, com verificação prévia
    de dados antes de criar a restrição no banco.
  - Troca de treinador com histórico (`Aluno.trocar_treinador()`), sem afetar a autoria das
    fichas já criadas.
  - Regras de vigência de matrícula e de validade da ficha de treino.
  - Correção de fuso horário no registro de frequência.
  - Painel administrativo ajustado para preservar a integridade do histórico de vínculos.
  - Comando de dados de demonstração (`criar_dados_demo`).
  - Guia da estrutura do backend para quem for desenvolver as demais funcionalidades.
  - 45 testes automatizados cobrindo essas regras e o painel integrado.
- [x] **Integração do frontend (painel Impulse Fit):** templates, CSS e JavaScript recebidos do grupo
      integrados em `/painel/` (somente Administrador), ainda com dados de demonstração. Detalhes e
      o que falta ligar ao banco em [docs/INTEGRACAO_FRONTEND.md](docs/INTEGRACAO_FRONTEND.md).
- [x] **Login, perfis, cadastros, vínculos, matrículas, fichas, frequência, avisos e relatórios** (telas
      e regras descritas acima).
- [x] **Presença pelo administrador (RF20 e RN05), planos (RF16) e catálogo de exercícios (RF19):** telas
      próprias no painel.
- [x] **LGPD (RNF03):** termo versionado, aceite e revogação com data, hora, versão e hash do texto.
- [x] **Auditoria (RNF04):** trilha imutável de matrículas, vínculos, fichas e frequência.
- [x] **Desempenho (RNF05):** medido; veja [docs/MATRIZ_REQUISITOS.md](docs/MATRIZ_REQUISITOS.md).
- [ ] **Backup diário (RNF06):** não implementado nesta entrega (declarado na matriz de requisitos).

## Regras de negócio já garantidas pelo backend

- Um aluno possui no máximo uma ficha de treino ativa por vez.
- Uma ficha possui no máximo um registro por dia da semana.
- Um aluno possui no máximo um vínculo aberto com um treinador por vez.
- No máximo um registro de presença por aluno por dia.
- E-mail, CPF, CREF e nome de grupo muscular são únicos no sistema.
- Consentimentos LGPD e registros de auditoria são imutáveis: não se edita nem se apaga (nem pelo Django Admin).
- Registros em uso (um exercício do catálogo, por exemplo) não podem ser excluídos
  indevidamente; o sistema prevê inativação no lugar da exclusão.


### Registro administrativo de presença (RF20 e RN05)

No painel do administrador, acesse `/painel/frequencia/` pelo menu Frequência. Selecione o aluno, a data e o horário local e confirme. O servidor exige matrícula vigente na data e impede registros futuros. Administradores e treinadores compartilham a mesma regra de unicidade por aluno e dia, garantida pelo banco. A tela é exclusiva do perfil administrador.

Para verificar os novos testes: `python manage.py test dashboard.test_frequencia`. Para verificar regressões: `python manage.py test`. Evidências em [docs/RF20_RN05.md](docs/RF20_RN05.md); matriz completa em [docs/MATRIZ_REQUISITOS.md](docs/MATRIZ_REQUISITOS.md). Validação manual confirmada pela integrante Samilly: interface, registro válido, bloqueio por matrícula e duplicidade.
