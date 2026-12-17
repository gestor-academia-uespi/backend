# Documento de Requisitos — Sistema de Gestão de Academia

Nov 10, 2026 · @fabbio anderson silva borges

## 1. Visão geral

O sistema gerencia alunos, treinadores, matrículas, fichas de treino e frequência de uma academia. Cada aluno com matrícula ativa vê sua ficha de treino; cada treinador acompanha os seus alunos; o administrador controla o cadastro geral.

**Dentro do escopo**

- Cadastro de alunos, treinadores, planos e matrículas
- Catálogo padrão de exercícios
- Fichas de treino por dia da semana, com validade e aviso de renovação
- Registro manual de frequência
- Painéis por perfil (aluno, treinador, administrador)

**Fora do escopo nesta versão**

- Pagamentos online e cobrança automática
- Controle de acesso físico (catraca, QR code)
- Avaliação física e aplicativo nativo

## 2. Perfis de acesso

O sistema tem três perfis. Cada usuário tem exatamente um perfil e vê apenas os dados que o perfil permite.

| Perfil | Quem é | O que vê | O que altera |
| --- | --- | --- | --- |
| Aluno | Pessoa com matrícula ativa | A própria matrícula, a ficha de treino atual, o histórico de frequência | Nada na ficha; apenas os próprios dados de contato e senha |
| Treinador | Profissional da academia | Os alunos vinculados a ele, suas fichas e frequência | Fichas de treino (incluindo carga), frequência e observações dos seus alunos |
| Administrador | Gestor da academia | Todos os dados do sistema | Cadastros de alunos, treinadores, planos, matrículas, vínculos e catálogo de exercícios |

## 3. Regras de negócio

| ID | Regra |
| --- | --- |
| RN01 | Aluno com matrícula vencida, trancada ou cancelada perde o acesso ao sistema. Ao tentar entrar, vê apenas uma mensagem informando a situação e orientando procurar a recepção. |
| RN02 | O acesso é restabelecido automaticamente quando o administrador renova a matrícula. |
| RN03 | Cada aluno tem exatamente um treinador responsável por vez. A troca de treinador é feita só pelo administrador e fica registrada no histórico. |
| RN04 | Somente o treinador responsável pode criar ou alterar a ficha do aluno, incluindo carga, séries e repetições. O aluno apenas visualiza. |
| RN05 | A frequência é registrada manualmente pelo treinador ou pelo administrador, com data e hora. Não pode haver dois registros do mesmo aluno no mesmo dia. |
| RN06 | Toda ficha de treino tem data de início e data de validade. |
| RN07 | O sistema avisa o treinador e o aluno quando a ficha estiver a 7 dias do vencimento. |
| RN08 | Cada aluno tem no máximo uma ficha ativa. Ao criar uma nova, a anterior vai para o histórico e continua consultável. |
| RN09 | Os exercícios da ficha são escolhidos do catálogo padrão mantido pelo administrador. Não é permitido cadastrar exercício em texto livre dentro da ficha. |
| RN10 | Exercício do catálogo que já foi usado em alguma ficha não pode ser excluído, apenas inativado. |
| RN11 | O treinador vê e altera somente os alunos vinculados a ele. |

## 4. Requisitos funcionais

| ID | Perfil | Requisito | Regras |
| --- | --- | --- | --- |
| RF01 | Todos | Entrar no sistema com e-mail e senha e recuperar a senha por e-mail | RN01 |
| RF02 | Aluno | Ver os dados da matrícula: plano, data de início, vencimento e situação | RN01 |
| RF03 | Aluno | Ver a ficha ativa organizada por dia da semana, com nome do exercício, forma de execução, séries, repetições, carga e descanso | RN04 |
| RF04 | Aluno | Ver o nome do treinador responsável e a validade da ficha | RN03, RN06 |
| RF05 | Aluno | Ver o próprio histórico de frequência e de fichas anteriores | RN08 |
| RF06 | Aluno | Receber aviso de ficha próxima do vencimento | RN07 |
| RF07 | Treinador | Listar seus alunos com situação da matrícula, validade da ficha e última presença | RN11 |
| RF08 | Treinador | Criar ficha de treino: definir dias da semana e, para cada dia, os exercícios do catálogo com séries, repetições, carga, descanso e observação | RN04, RN06, RN09 |
| RF09 | Treinador | Editar a ficha ativa, incluindo ajuste de carga | RN04 |
| RF10 | Treinador | Renovar ficha a partir de uma cópia da anterior | RN08 |
| RF11 | Treinador | Registrar presença manualmente para um ou vários alunos | RN05 |
| RF12 | Treinador | Ver frequência por aluno em um período | RN11 |
| RF13 | Treinador | Receber lista de fichas que vencem nos próximos 7 dias | RN07 |
| RF14 | Administrador | Cadastrar, editar e inativar alunos | — |
| RF15 | Administrador | Cadastrar, editar e inativar treinadores | — |
| RF16 | Administrador | Gerenciar planos: cadastrar, editar, consultar, filtrar e ativar ou inativar planos (nome, duração e valor) | — |
| RF17 | Administrador | Criar, renovar, trancar e cancelar matrículas | RN01, RN02 |
| RF18 | Administrador | Vincular ou trocar o treinador de um aluno | RN03 |
| RF19 | Administrador | Gerenciar o catálogo de exercícios: cadastrar, editar, consultar, filtrar e ativar ou inativar exercícios, com nome, grupo muscular, forma de execução e link de mídia | RN09, RN10 |
| RF20 | Administrador | Registrar presença de qualquer aluno | RN05 |
| RF21 | Administrador | Ver relatórios: alunos ativos e inativos, matrículas a vencer, frequência geral e alunos por treinador | — |

## 5. Histórias de usuário

As histórias abaixo cobrem os fluxos principais. Os critérios seguem o formato Dado / Quando / Então.

### HU01 — Aluno consulta o treino do dia (RF03)

Como **aluno**, quero ver o treino do dia da semana atual para saber o que fazer na academia.

1. Dado um aluno com matrícula ativa e ficha ativa, quando ele entra no sistema, então vê direto o treino do dia atual.
2. Dado o treino exibido, então cada exercício mostra nome, forma de execução, séries, repetições, carga e descanso.
3. Dado um dia sem treino na ficha, então o sistema mostra "Dia de descanso" e permite ver os outros dias.
4. Dado um aluno sem ficha ativa, então o sistema mostra "Sua ficha ainda não foi montada. Procure seu treinador."

### HU02 — Bloqueio por matrícula vencida (RN01)

Como **administrador**, quero que alunos com matrícula vencida percam o acesso para garantir que só alunos em dia usem o sistema.

1. Dado um aluno cuja matrícula venceu ontem, quando ele tenta entrar, então vê apenas a mensagem de matrícula vencida e não acessa ficha nem histórico.
2. Dado que o administrador renovou a matrícula, quando o aluno entra de novo, então o acesso volta normalmente.

### HU03 — Treinador monta a ficha (RF08)

Como **treinador**, quero montar a ficha do meu aluno por dia da semana usando o catálogo para não digitar exercícios repetidos.

1. Dado um aluno vinculado a mim, quando crio a ficha, então escolho os dias da semana e a data de validade.
2. Dado um dia selecionado, quando adiciono exercício, então só posso escolher itens ativos do catálogo, com busca por nome ou grupo muscular.
3. Dado um exercício adicionado, então séries e repetições são obrigatórios; carga, descanso e observação são opcionais.
4. Dado que o aluno já tem ficha ativa, quando salvo a nova, então a anterior vai para o histórico.
5. Dado um aluno de outro treinador, então não consigo abrir nem alterar a ficha dele.

### HU04 — Aviso de renovação da ficha (RN07)

Como **treinador**, quero ser avisado das fichas perto de vencer para renovar a tempo.

1. Dada uma ficha que vence em 7 dias, então ela aparece na lista "Fichas a vencer" do treinador e o aluno vê um aviso na tela inicial.
2. Dada uma ficha vencida, então o aluno continua vendo o treino, marcado como "Ficha vencida".

### HU05 — Registro manual de frequência (RF11)

Como **treinador**, quero registrar a presença dos meus alunos para acompanhar a frequência.

1. Dada a lista dos meus alunos, quando marco um ou vários e confirmo, então é gravada uma presença com a data e hora atuais e quem registrou.
2. Dado um aluno que já tem presença no dia, então o sistema não grava outra e avisa.
3. Dado um aluno com matrícula vencida, então o sistema não permite registrar presença.


### HU06 — Gerenciamento de planos (RF16)

Como **administrador**, quero gerenciar os planos da academia para manter atualizadas as opções oferecidas aos alunos.

1. Dado que sou administrador, quando acesso a tela de planos, então consigo consultar os planos cadastrados e visualizar sua situação.
2. Dado que preciso cadastrar um plano, quando informo nome, duração e valor válidos, então o sistema salva o plano.
3. Dado um plano cadastrado, quando solicito sua edição, então consigo atualizar seus dados.
4. Dado que preciso localizar um plano, então posso filtrar a listagem pelo nome e pela situação (ativos ou inativos).
5. Dado um plano com duração inferior a um mês ou valor menor ou igual a zero, quando tento salvá-lo, então o sistema impede o cadastro e apresenta a validação correspondente.
6. Dado um plano cadastrado, quando solicito sua inativação ou reativação, então o sistema atualiza sua situação sem excluir o registro.
7. Dado um usuário que não seja administrador, quando tenta acessar as funcionalidades administrativas de planos, então o acesso é negado.

### HU07 — Gerenciamento do catálogo de exercícios (RF19)

Como **administrador**, quero gerenciar o catálogo de exercícios para disponibilizar opções padronizadas aos treinadores na montagem das fichas.

1. Dado que sou administrador, quando acesso o catálogo, então consigo consultar os exercícios cadastrados e suas situações.
2. Dado que preciso cadastrar um exercício, quando informo nome, grupo muscular e forma de execução, então o sistema salva o exercício, permitindo também informar um link de mídia.
3. Dado um exercício cadastrado, quando solicito sua edição, então consigo atualizar suas informações.
4. Dado que preciso localizar um exercício, então posso filtrar a listagem pelo nome, grupo muscular e situação (ativos ou inativos).
5. Dado que já existe um exercício com determinado nome, quando tento cadastrar outro com o mesmo nome, desconsiderando diferenças entre letras maiúsculas e minúsculas, então o sistema impede o cadastro duplicado.
6. Dado um exercício que já foi utilizado em uma ficha, então ele não deve ser excluído; sua disponibilidade deve ser controlada por inativação, preservando o histórico das fichas (RN10).
7. Dado um exercício cadastrado, quando solicito sua inativação ou reativação, então o sistema atualiza sua situação sem excluir o registro.
8. Dado um usuário que não seja administrador, quando tenta acessar as funcionalidades administrativas do catálogo, então o acesso é negado.

## 6. Requisitos não funcionais

| ID | Categoria | Requisito |
| --- | --- | --- |
| RNF01 | Usabilidade | A tela do aluno funciona bem no celular (layout responsivo), pois ele consulta o treino dentro da academia. |
| RNF02 | Segurança | Controle de acesso por perfil checado no servidor, não só na interface. Senhas guardadas com hash. |
| RNF03 | Privacidade | Tratamento de dados pessoais conforme a LGPD, com termo de consentimento no cadastro do aluno. |
| RNF04 | Auditoria | Alterações em ficha, matrícula, vínculo de treinador e frequência guardam quem alterou e quando. |
| RNF05 | Desempenho | O treino do dia carrega em até 2 segundos em conexão 4G. |
| RNF06 | Disponibilidade | Sistema disponível no horário de funcionamento da academia, com backup diário do banco de dados. |

## 7. Modelo de dados

Onze entidades sustentam os requisitos. A ficha é o centro: liga aluno, treinador e exercícios do catálogo.

| Entidade | Atributos principais | Relacionamentos |
| --- | --- | --- |
| Usuário | nome, e-mail, senha (hash), perfil, ativo | 1:1 com Aluno ou Treinador |
| Aluno | CPF, data de nascimento, telefone, consentimento LGPD | N:1 Treinador (atual); 1:N Matrícula, FichaTreino, Frequência |
| Treinador | CREF, telefone, especialidade | 1:N Aluno, FichaTreino |
| HistoricoVinculo | aluno, treinador, data início, data fim | registra trocas de treinador (RN03) |
| Plano | nome, duração em meses, valor, ativo | 1:N Matrícula |
| Matrícula | aluno, plano, data início, data vencimento, situação (ativa, vencida, trancada, cancelada) | N:1 Aluno, Plano |
| Exercício | nome, grupo muscular, forma de execução, link de mídia, ativo | 1:N ItemTreino |
| FichaTreino | aluno, treinador, data início, data validade, situação (ativa, histórico), observação | 1:N DiaTreino |
| DiaTreino | ficha, dia da semana, nome do treino (ex.: Treino A — Peito) | 1:N ItemTreino |
| ItemTreino | dia, exercício, ordem, séries, repetições, carga (kg), descanso (s), observação | N:1 Exercício |
| Frequência | aluno, data e hora, registrado por | N:1 Aluno; único por aluno e dia (RN05) |

O campo "repetições" deve aceitar texto curto (ex.: "12", "10-12", "até a falha"), pois nem toda prescrição é um número fixo.

## 8. Pontos em aberto

- [ ] A regra 6 (catálogo) foi respondida com "Sim". Este documento assume **catálogo padrão obrigatório**. Confirmar.
- [ ] Qual a validade padrão de uma ficha (ex.: 30, 45 ou 60 dias)? O treinador pode alterar?
- [ ] Os 7 dias de antecedência do aviso de renovação estão bons?
- [ ] Quem registra a frequência: só o treinador, só a recepção (administrador) ou os dois?
- [ ] Por onde sai o aviso de renovação: só dentro do sistema, por e-mail ou por WhatsApp?
- [ ] O aluno precisa marcar os exercícios como feitos, ou basta visualizar?
- [ ] Haverá mais de uma unidade da academia no mesmo sistema?
