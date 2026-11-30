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
frontend. O Django REST Framework está instalado (herdado da base do professor), mas não está
em uso: o sistema é feito com Templates, Views e Forms tradicionais do Django.

## Perfis de usuário

- **Aluno:** consulta seus dados, seu treinador, sua ficha de treino por dia da semana e sua
  frequência. Acesso condicionado a ter matrícula vigente.
- **Treinador:** cadastra e gerencia seus próprios alunos, cria e edita fichas de treino,
  registra presença.
- **Administrador:** cadastra alunos e treinadores, gerencia planos, matrículas, vínculos e o
  catálogo de exercícios. Usa o painel `/admin/` do Django e, nas fases seguintes, telas
  próprias para o que envolve regra de negócio.

## Painel do administrador

Depois de `migrate` e `criar_dados_demo`, entre em `/admin/` com `admin@demo.academia.local`
(senha `demo12345`) e abra `/painel/`. A tela de login própria (`/entrar/`) ainda não existe.

## Estrutura do projeto

```
config/        configurações do projeto e rotas principais
accounts/      Usuario, Treinador, Aluno, HistoricoVinculo; login e permissões
treinos/       GrupoMuscular, Exercicio (catálogo), FichaTreino, DiaTreino, ItemTreino
planos/        Plano, Matricula
frequencia/    Frequencia
dashboard/     painel do administrador (frontend Impulse Fit): rotas e views
templates/     templates globais (base.html, páginas de erro) e templates/dashboard/
static/        CSS e JavaScript globais e static/dashboard/
docs/          documento de requisitos do professor e guia da estrutura do backend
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
- [ ] **Fase 2 — Fichas de treino (telas e funcionalidades)**
- [ ] **Fase 3 — Planos e matrículas (telas e funcionalidades)**
- [ ] **Fase 4 — Frequência**
- [ ] **Fase 5 — Avisos e relatórios**
- [ ] **Fase 6 — Auditoria e acabamento final**

## Regras de negócio já garantidas pelo backend

- Um aluno possui no máximo uma ficha de treino ativa por vez.
- Uma ficha possui no máximo um registro por dia da semana.
- Um aluno possui no máximo um vínculo aberto com um treinador por vez.
- No máximo um registro de presença por aluno por dia.
- E-mail, CPF, CREF e nome de grupo muscular são únicos no sistema.
- Registros em uso (um exercício do catálogo, por exemplo) não podem ser excluídos
  indevidamente; o sistema prevê inativação no lugar da exclusão.
