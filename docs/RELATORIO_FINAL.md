# Relatório técnico final — Impulse Fit

**Curso:** Bacharelado em Ciência da Computação  
**Projeto:** Impulse Fit — Sistema de Gestão de Academia  
**Equipe:** Roberto Tajra, Samilly, Antonio e Joelson  
**Repositório:** https://github.com/gestor-academia-uespi/backend  
**Data:** dezembro de 2026

## 1. Apresentação

O Impulse Fit é um sistema web para apoiar o gerenciamento das atividades de uma academia. A aplicação organiza as permissões em três perfis principais — administrador, treinador e aluno — e reúne funcionalidades de cadastro, gerenciamento de planos e matrículas, catálogo de exercícios, fichas de treino e frequência.

## 2. Objetivo

O objetivo do projeto é oferecer uma aplicação centralizada para apoiar a administração da academia e a comunicação operacional entre administradores, treinadores e alunos, respeitando as regras de acesso e de negócio definidas para cada perfil.

## 3. Tecnologias e arquitetura

O backend foi desenvolvido com Python e Django, utilizando a arquitetura tradicional de aplicações Django, com modelos, views, formulários, templates e rotas. A interface utiliza Django Templates, HTML, CSS e JavaScript. O ambiente de desenvolvimento/demonstração utiliza SQLite.

A configuração efetiva de dependências deve ser consultada em `requirements.txt`. As configurações sensíveis são fornecidas por variáveis de ambiente, conforme o arquivo `.env.example`.

## 4. Perfis e funcionalidades

### 4.1 Administrador
Gerencia informações da academia, incluindo alunos, treinadores, planos, catálogo de exercícios e matrículas. Também pode registrar presença de qualquer aluno e consultar a trilha de auditoria.

### 4.2 Treinador
Acompanha os alunos vinculados, cria e edita fichas de treino com exercícios do catálogo e registra/consulta frequência de acordo com suas permissões.

### 4.3 Aluno
Consulta o treino do dia, informações da ficha, histórico e dados cadastrais disponíveis para seu perfil. O acesso às funcionalidades de treino depende das regras de matrícula e ficha vigentes.

## 5. Correções e requisitos destacados

### 5.1 RF16 — Gerenciamento de planos
Foi disponibilizada uma tela própria para que o administrador cadastre e gerencie planos pela interface da aplicação, sem depender exclusivamente do Django Admin.

### 5.2 RF19 — Catálogo de exercícios
Foi disponibilizada uma tela própria para manutenção do catálogo de exercícios, com informações utilizadas pelos treinadores na elaboração das fichas.

### 5.3 RF20 / RN05 — Registro de presença e não duplicidade
O administrador pode registrar a presença de qualquer aluno. A regra de negócio impede registros duplicados para o mesmo aluno na mesma data. O registro armazena a data/hora e identifica o responsável conforme a implementação do sistema.

### 5.4 RNF03 — LGPD e consentimento
O sistema disponibiliza o termo para consulta em `/termo-lgpd/` e mantém registros de consentimento associados ao aluno. Os registros incluem versão do termo e hash, permitindo identificar a versão aceita, além de data/hora e responsável pelo registro.

O estado atual do consentimento é refletido no cadastro do aluno e o histórico preserva os eventos. A revogação é solicitada pelo titular e registrada por um responsável administrativo na edição do cadastro. A interface do aluno não possui botão próprio de revogação nesta versão.

### 5.5 RNF04 — Trilha de auditoria
A aplicação mantém registros das operações configuradas, incluindo responsável, data/hora, tipo de operação, objeto afetado e dados anteriores/posteriores quando aplicável. A consulta administrativa está disponível em `/painel/auditoria/`. Os registros são protegidos contra edição e exclusão pela aplicação.

A cobertura da auditoria limita-se aos modelos e operações instrumentados; portanto, não se afirma que toda ação de todos os módulos seja registrada.

### 5.6 RNF05 — Desempenho
Foi disponibilizado o comando `python manage.py medir_treino_do_dia`, que mede o tempo de resposta do servidor para a página de treino do dia. O procedimento descarta uma requisição de aquecimento e mede um conjunto de requisições, apresentando mínimo, média, p95, máximo e tamanho da resposta.

O critério adotado é p95 menor ou igual a 2 segundos. Essa medição considera o processamento no servidor, incluindo acesso ao banco de dados e renderização da resposta; não mede a latência da rede, o navegador ou o tempo total percebido pelo usuário.

**Resultados da execução final:** preencher a tabela abaixo exclusivamente com os valores reais obtidos no ambiente de entrega.

| Indicador | Resultado |
|---|---|
| Requisições medidas | [PREENCHER] |
| Mínimo | [PREENCHER] |
| Média | [PREENCHER] |
| p95 | [PREENCHER] |
| Máximo | [PREENCHER] |
| Tamanho da página | [PREENCHER] |
| Critério p95 ≤ 2 s | [ATENDIDO / NÃO ATENDIDO] |

### 5.7 RNF06 — Backup diário
O backup diário não foi implementado nesta versão, pois foi tratado como opcional conforme orientação recebida do professor.

## 6. Testes e validação

A equipe informou que os testes foram concluídos com êxito. Os comandos de verificação utilizados no projeto incluem:

```bash
python manage.py check
python manage.py makemigrations --check
python manage.py test
```

A medição de desempenho é executada separadamente por:

```bash
python manage.py medir_treino_do_dia
```

Os resultados numéricos dessa execução devem ser registrados na seção 5.6 com base na saída real do terminal. A afirmação de sucesso dos testes deve ser acompanhada, quando possível, de captura da saída do terminal ou do histórico de execução.

## 7. Dados de demonstração e privacidade

O projeto disponibiliza o comando `python manage.py criar_dados_demo` para preparar dados fictícios de demonstração. Para apresentações, recomenda-se utilizar exclusivamente contas e dados demonstrativos, sem expor informações pessoais reais.

## 8. Participação da equipe

A divisão de responsabilidades está detalhada em `docs/RELATORIO_PARTICIPACAO.md`. O histórico de commits do repositório complementa a identificação das contribuições individuais.

## 9. Repositório e entrega

Código-fonte: https://github.com/gestor-academia-uespi/backend

A entrega deve incluir o repositório atualizado, documentação, matriz de requisitos, relatório de participação e vídeo de demonstração, conforme as orientações recebidas para o trabalho.

## 10. Considerações finais

As correções finais ampliaram a gestão administrativa e reforçaram controles relacionados à frequência, privacidade, rastreabilidade e desempenho. Permanecem documentados os limites de escopo, especialmente a cobertura parcial da auditoria, o fluxo administrativo de revogação do consentimento, a natureza da medição de desempenho e a não implementação do backup diário opcional.
