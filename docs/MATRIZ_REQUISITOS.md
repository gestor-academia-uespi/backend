# Matriz de requisitos — Impulse Fit

**Projeto:** Impulse Fit — Sistema de Gestão de Academia  
**Repositório:** https://github.com/gestor-academia-uespi/backend  
**Versão:** documentação de entrega — dezembro de 2026

Esta matriz resume os requisitos envolvidos nas correções finais. Para os demais RF/RN do escopo original, mantenha a matriz completa já existente no projeto e consolide nela os estados descritos abaixo.

| Requisito | Descrição/critério de verificação | Situação documentada | Evidência para apresentação |
|---|---|---|---|
| RF16 | Administrador cadastra e gerencia planos em tela própria. | Implementado | Tela de listagem e formulário de plano no painel. |
| RF19 | Administrador gerencia o catálogo de exercícios em tela própria. | Implementado | Tela do catálogo e formulário de exercício. |
| RF20 | Administrador registra presença de qualquer aluno. | Implementado | Registrar presença com usuário administrador. |
| RN05 | Impedir duplicidade de presença do mesmo aluno no mesmo dia. | Implementado | Tentar registrar novamente no mesmo dia e demonstrar a rejeição/ausência de duplicidade. |
| RNF03 | Registrar consentimento LGPD e preservar evidências do aceite/revogação. | Implementado | Termo público, campo de consentimento, versão/hash e histórico no cadastro do aluno. |
| RNF04 | Manter trilha de auditoria protegida contra alterações indevidas. | Implementado para modelos/operações configurados | Tela de auditoria com responsável, data/hora, operação e dados antes/depois. |
| RNF05 | Verificar desempenho da página de treino do dia. | Implementado com comando de medição e teste automatizado | Saída real de `python manage.py medir_treino_do_dia`; critério p95 ≤ 2 s. |
| RNF06 | Realizar backup diário. | Não implementado; tratado como opcional conforme orientação do professor | Informar como limitação/escopo, sem declarar implementação. |

## Detalhamento das evidências

### RF16 — Gerenciamento de planos
A demonstração deve apresentar a tela administrativa própria, a listagem e, se possível, o formulário de cadastro/edição. A evidência deve ser obtida na versão final executada.

### RF19 — Catálogo de exercícios
A demonstração deve apresentar a tela própria do catálogo, com os campos disponíveis para manutenção dos exercícios. O catálogo é utilizado na montagem das fichas de treino.

### RF20 / RN05 — Frequência
O administrador pode registrar presença de qualquer aluno. A regra impede mais de um registro para o mesmo aluno na mesma data. Para comprovação, utilizar aluno fictício e demonstrar o comportamento ao tentar repetir o registro no mesmo dia.

### RNF03 — LGPD
O termo é disponibilizado para consulta em `/termo-lgpd/`. O cadastro administrativo registra o consentimento, a versão e o hash do termo. O sistema mantém histórico dos eventos de consentimento. A revogação é solicitada pelo titular e registrada por responsável administrativo na edição do cadastro. **Não declarar que existe botão de revogação na área do aluno**, pois esse fluxo não está implementado nessa interface.

### RNF04 — Auditoria
A consulta administrativa está disponível em `/painel/auditoria/`. A trilha registra as operações configuradas e apresenta informações como usuário responsável, data/hora, operação, objeto e dados anteriores/posteriores. Os registros são protegidos contra edição/exclusão pela aplicação. O escopo é limitado aos modelos e operações instrumentados; não afirmar que todas as ações do sistema são auditadas.

### RNF05 — Desempenho
O comando `python manage.py medir_treino_do_dia` mede a resposta do servidor para a página do treino do dia, descartando uma requisição de aquecimento e calculando estatísticas das requisições seguintes. O indicador principal é o percentil 95 (p95), com limite de até 2 segundos. A medição não representa latência de internet, navegador ou dispositivo do usuário.

**Resultados medidos no ambiente de entrega (preencher com a saída real do comando):**

| Indicador | Resultado |
|---|---|
| Quantidade de requisições medidas | [PREENCHER] |
| Tempo mínimo | [PREENCHER] |
| Tempo médio | [PREENCHER] |
| p95 | [PREENCHER] |
| Tempo máximo | [PREENCHER] |
| Tamanho da resposta | [PREENCHER] |
| Critério p95 ≤ 2 s | [ATENDIDO / NÃO ATENDIDO] |

### RNF06 — Backup
O backup diário não foi implementado nesta versão, pois foi tratado como opcional conforme orientação recebida do professor. Deve permanecer identificado como não implementado.
