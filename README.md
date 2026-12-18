# Impulse Fit — Sistema de Gestão de Academia

Sistema web para gerenciamento de uma academia, desenvolvido com Python e Django. A aplicação organiza o acesso de administradores, treinadores e alunos, oferecendo recursos de gerenciamento de cadastros, planos, matrículas, fichas de treino e frequência.

> **Atenção antes da entrega:** este README foi preparado a partir das informações disponíveis sobre as correções finais. Integre-o ao README já existente, preservando instruções específicas de instalação, dependências, estrutura de pastas e configurações que já estejam corretas no repositório.

## Perfis de acesso

- **Administrador:** gerencia alunos, treinadores, planos, catálogo de exercícios, matrículas e frequência; consulta registros de auditoria.
- **Treinador:** acompanha alunos vinculados, monta e atualiza fichas de treino e registra/consulta frequência conforme suas permissões.
- **Aluno:** consulta treino do dia, fichas e informações relacionadas à sua conta.

## Tecnologias

- Python
- Django
- SQLite no ambiente de demonstração/desenvolvimento
- Django Templates, HTML, CSS e JavaScript

Confira `requirements.txt` para a lista efetiva de dependências e `config/settings.py` para as configurações do projeto.

## Instalação e execução

Os comandos abaixo consideram Windows com PowerShell ou CMD. Em Linux/macOS, use `source venv/bin/activate` para ativar o ambiente virtual.

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Configure as variáveis de ambiente conforme `.env.example`. Não publique o arquivo `.env` real nem chaves secretas.

Aplique as migrações e inicie o servidor:

```bash
python manage.py migrate
python manage.py runserver
```

Acesse `http://127.0.0.1:8000/`.

## Dados de demonstração

O projeto possui o comando de criação de dados demonstrativos:

```bash
python manage.py criar_dados_demo
```

Use somente contas e dados fictícios em apresentações. As credenciais de demonstração devem ser conferidas no próprio ambiente antes de compartilhar o vídeo ou a documentação.

## Funcionalidades e correções destacadas

- **RF16 — Planos:** tela própria para cadastrar e gerenciar planos no painel administrativo.
- **RF19 — Catálogo de exercícios:** tela própria para gerenciar exercícios e suas informações.
- **RF20 / RN05 — Frequência:** o administrador pode registrar presença de qualquer aluno; o sistema evita duplicidade de presença do mesmo aluno no mesmo dia.
- **RNF03 — LGPD:** registro do consentimento, versão e hash do termo, com histórico de eventos de aceite/revogação. A operação de revogação é registrada pelo responsável administrativo na edição do cadastro; não há botão autônomo de revogação na área do aluno.
- **RNF04 — Auditoria:** trilha de auditoria para operações/modelos configurados, com responsável, data/hora, operação e dados anteriores/posteriores. Os registros são protegidos contra alteração e exclusão pela aplicação.
- **RNF05 — Desempenho:** comando de medição da resposta do servidor para a página de treino do dia.

## Testes e verificações

Execute:

```bash
python manage.py check
python manage.py makemigrations --check
python manage.py test
```

Para medir o desempenho da página de treino do dia:

```bash
python manage.py medir_treino_do_dia
```

O comando utiliza dados de demonstração e realiza uma requisição de aquecimento descartada, seguida de medições repetidas. O critério documentado para RNF05 é p95 de até 2 segundos. A medição considera o processamento no servidor (incluindo banco e renderização), não a latência da rede ou o tempo total percebido no navegador.

Registre no relatório final os valores efetivamente obtidos no ambiente de execução. Não utilize números ilustrativos como resultados reais.

## Requisitos não funcionais

- **RNF03 — LGPD:** implementado conforme os mecanismos descritos em `docs/MATRIZ_REQUISITOS.md`.
- **RNF04 — Auditoria:** implementado para os modelos e operações configurados; não significa que toda ação de todos os módulos seja auditada.
- **RNF05 — Desempenho:** medição automatizada disponível; preencher os resultados reais da execução na documentação de entrega.
- **RNF06 — Backup diário:** não implementado nesta entrega, tratado como opcional conforme orientação recebida do professor.

## Documentação

- `docs/MATRIZ_REQUISITOS.md` — situação dos requisitos destacados.
- `docs/RELATORIO_PARTICIPACAO.md` — resumo das contribuições dos integrantes.
- `docs/RELATORIO_FINAL.md` — relatório técnico para a entrega.

## Repositório

https://github.com/gestor-academia-uespi/backend

## Segurança

- Use `DEBUG=False` em produção.
- Defina `DJANGO_SECRET_KEY` por variável de ambiente.
- Restrinja `ALLOWED_HOSTS` aos domínios necessários.
- Não versione `.env`, banco de dados com dados reais, senhas ou informações pessoais.
- Utilize dados fictícios em demonstrações e capturas de tela.
