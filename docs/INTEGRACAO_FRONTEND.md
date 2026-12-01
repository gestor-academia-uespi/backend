# Integração do frontend (painel "Impulse Fit")

> **Atualização:** as telas deste documento já estão ligadas ao banco e `/entrar/` existe. O que vale hoje está
> no README (seção "Funcionalidades e rotas"). O texto abaixo registra a integração inicial.

O frontend recebido em `frontend.rar` (templates, CSS e JavaScript do painel do administrador) foi
integrado a este projeto. O arquivo original trazia só a parte visual: os templates chamam rotas
(`inicio`, `alunos`, `matriculas`...) que não existiam no projeto. Esta integração criou essas rotas
e as views mínimas para que as telas abram dentro do Django. **Nenhum model ou migration foi alterado.**

## Como ver o painel

```bash
python manage.py migrate
python manage.py criar_dados_demo
python manage.py runserver
```

1. Entre em `http://127.0.0.1:8000/admin/` com `admin@demo.academia.local` / `demo12345`.
2. Abra `http://127.0.0.1:8000/painel/`.

A tela de login própria (`/entrar/`) ainda não existe; por isso o login passa pelo `/admin/`. A sessão
é a mesma, então o painel reconhece o administrador.

## O que foi integrado

| Origem (`frontend.rar`) | Destino no projeto |
|---|---|
| `static/dashboard/css/style.css` | `static/dashboard/css/style.css` |
| `static/dashboard/js/alunos.js` | `static/dashboard/js/alunos.js` |
| `templates/dashboard/*.html` (4 arquivos) | `templates/dashboard/` |
| `readme` | `docs/FRONTEND_README.md` |
| `.gitattributes` | `.gitattributes` |

Criado: o app `dashboard/` (apenas `urls.py` e `views.py`, mais `apps.py` e `tests.py`), registrado em
`INSTALLED_APPS`. Justificativa: separa a camada visual do painel dos apps de domínio, e as pastas
`templates/dashboard/` e `static/dashboard/` já seguiam esse nome.

## Rotas

| URL | Nome | Template | Situação |
|---|---|---|---|
| `/painel/` | `dashboard:inicio` | `index.html` | dados de demonstração |
| `/painel/alunos/` | `dashboard:alunos` | `alunos.html` | dados de demonstração |
| `/painel/matriculas/` | `dashboard:matriculas` | `matriculas.html` | dados de demonstração |
| `/painel/treinos/` | `dashboard:treinos` | `treinos.html` | fichas de todos os alunos (consulta, com filtros) |
| `/painel/financeiro/` | `dashboard:financeiro` | `financeiro.html` | valores contratados nos planos das matrículas (o sistema não registra pagamentos) |
| `/painel/configuracoes/` | `dashboard:configuracoes` | `configuracoes.html` | planos, catálogo de exercícios e parâmetros, com atalhos para o Django Admin |
| `/painel/produtos/` | `dashboard:produtos` | `pagina.html` | informativo (sem requisitos nem model) |
| `/painel/relatorios/` | `dashboard:relatorios` | `relatorios.html` | relatórios com dados reais |

Todas exigem perfil **Administrador**, verificado no servidor (`@somente_administrador`). Anônimo vai
para o login; aluno e treinador recebem 403.

## Decisões da integração

- **Prefixo `/painel/`**: a raiz `/` já é a página inicial pública (`accounts:home`).
- **Namespace `dashboard:`**: evita colisão de nomes como `alunos` e `treinos` com rotas futuras de
  outros apps. Os templates foram ajustados para usar o namespace.
- **`LOGIN_URL` mantido** em `/entrar/`, para a tela de login que ainda será criada.

## Correções feitas nos templates do frontend

1. Os nomes de rota passaram a usar o namespace (`{% url 'dashboard:alunos' %}`).
2. `alunos.html` tinha o menu com links fixos (`/`, `/alunos/`, `#`); agora usa as rotas, como os demais.
3. `alunos.html` carregava `dashboard/alunos.js`, caminho que não existe; o arquivo está em
   `dashboard/js/alunos.js`. Sem a correção, a tela de alunos ficava sem JavaScript.

## O que ainda é demonstração e como ligar ao backend

Hoje os números, as tabelas e os formulários são fixos ou funcionam só no navegador: ao "cadastrar"
um aluno ou matrícula, a linha aparece na tela e **nada é salvo** no banco.

| Tela | Elemento | O que existe no backend |
|---|---|---|
| Dashboard | Total de alunos | `Aluno.objects.count()` |
| Dashboard | Alunos ativos | `Matricula.objects.vigentes().values('aluno').distinct().count()` |
| Dashboard | Mensalidades recebidas, Resumo financeiro | **não existe** model de pagamentos |
| Dashboard | Produtos cadastrados | **não existe** model de produtos |
| Dashboard | Atividades recentes | **não existe** (auditoria prevista para a Fase 6) |
| Alunos | Lista e telefone | `Aluno.objects.select_related('usuario')`, `usuario.get_full_name()`, `aluno.telefone` |
| Alunos | Plano, matrícula, situação | `aluno.matriculas`, `aluno.tem_matricula_vigente()`, `matricula.situacao_efetiva` |
| Alunos | Pesquisa por nome | hoje é filtro em JavaScript; ligar a um filtro no servidor |
| Alunos | Novo aluno | criar `Usuario` + `Aluno` juntos, em transação. O formulário atual pede nome, telefone, plano e data; o cadastro exige também e-mail, senha, CPF, data de nascimento e consentimento LGPD |
| Alunos | Excluir | **inativar** (`usuario.is_active = False`), nunca apagar |
| Alunos e Matrículas | Opções de plano (Mensal, Diária, 3 dias por semana) | carregar de `Plano.objects.all()` |
| Matrículas | Cards de total, ativas e canceladas | contar `Matricula` por `situacao_efetiva` |
| Matrículas | Card "Pendentes" | **não existe** situação equivalente: são ATIVA, VENCIDA, TRANCADA e CANCELADA |
| Matrículas | Lista e valor | `Matricula` (`data_inicio`) e `plano.valor` |
| Matrículas | Alterar status | ATIVA, TRANCADA ou CANCELADA (VENCIDA é calculada pela data) |
| Matrículas | Excluir | **cancelar** (`CANCELADA`) |
| Relatórios | placeholder | corresponde ao RF21 do documento de requisitos |
| Treinos | placeholder | fichas (RF08 a RF10) pertencem ao treinador; definir onde ficam no painel |

## Cuidados ao ligar ao backend

- Os formulários são só JavaScript: usar `<form method="post">` com `{% csrf_token %}`.
- `matriculas.html` monta as linhas com `innerHTML` a partir do texto digitado. Com dados reais, deixar
  o servidor renderizar a lista (o template do Django escapa o HTML automaticamente).
- Novas views do painel devem usar `@somente_administrador` (já em `dashboard/views.py`).
- Cadastro, validação de CPF e demais regras seguem o que está em `docs/ESTRUTURA_BACKEND.md`.

## Pontos para o grupo decidir

1. **Escopo:** Financeiro, Produtos e a situação "Pendente" não constam no documento de requisitos nem
   têm models. Manter como placeholders, tirar do menu ou propor models (alteração de banco, a combinar
   com quem cuida do backend).
2. **Perfis:** o painel é só do Administrador. Treinador e Aluno ainda não têm interface.
3. **Identidade visual:** a página inicial pública usa laranja e ferro; o painel usa preto e vermelho.
   Decidir se unificam.
4. **Detalhe visual:** em `matriculas.html`, o texto de status ("Ativa", "Pendente") usa a classe
   `status`, que no CSS é um ponto verde de 8 px (usado no rodapé do menu). Provavelmente aparece
   deformado; conferir no navegador e usar outra classe.
