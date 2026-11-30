# Estrutura do backend

Guia para quem vai desenvolver telas, formulários, views e URLs em cima do backend. O que está
descrito aqui já existe e está testado. Se você precisar de um campo, tabela ou relacionamento
novo, **avise quem cuida do backend** antes de alterar qualquer `models.py` ou migration.

## 1. Como rodar

```bash
python -m venv venv
venv\Scripts\activate              # Windows (Linux/macOS: source venv/bin/activate)
pip install -r requirements.txt
python manage.py migrate
python manage.py criar_dados_demo  # dados fictícios (só funciona com DEBUG=True)
python manage.py runserver
python manage.py test              # roda todos os testes
```

Usuários fictícios (senha `demo12345`, e-mails no domínio `@demo.academia.local`):

| Usuário | Perfil | Cenário |
|---|---|---|
| `admin` | Administrador | acessa `/admin/` |
| `carlos`, `juliana` | Treinador | cada um com seus alunos |
| `ana` | Aluno | matrícula vigente, ficha com 3 dias |
| `bruno` | Aluno | matrícula e ficha **vencendo em 5 dias** |
| `carla` | Aluno | matrícula **vencida** (acesso bloqueado); já teve outro treinador |
| `diego` | Aluno | matrícula vigente, ficha **vencida** |
| `elisa` | Aluno | matrícula **trancada**, sem ficha |
| `fabio` | Aluno | recém-cadastrado: sem treinador, sem matrícula |

O comando pode ser executado quantas vezes quiser: não duplica registros e **não altera o que já
existe** (o que você mudar pelas telas ou pelo admin é preservado; ele só recria o que foi apagado).
As datas dos cenários são relativas ao dia em que foram criadas, então "envelhecem". Para
reaplicar as datas e situações originais, use `python manage.py criar_dados_demo --redefinir-cenarios`
(isso sobrescreve matrículas, validade das fichas e grupos dos dias dos alunos fictícios).

## 2. Apps

| App | Conteúdo |
|---|---|
| `accounts` | `Usuario`, `Treinador`, `Aluno`, `HistoricoVinculo`; decorator `perfil_required`; página inicial |
| `treinos` | `GrupoMuscular`, `Exercicio` (catálogo), `FichaTreino`, `DiaTreino`, `ItemTreino` |
| `planos` | `Plano`, `Matricula` |
| `frequencia` | `Frequencia` |
| `dashboard` | rotas e views do painel do administrador (frontend Impulse Fit); ver `docs/INTEGRACAO_FRONTEND.md` |

## 3. Models e relacionamentos

```
Usuario (perfil: ALUNO | TREINADOR | ADMIN)
 ├─ 1:1 ─ Treinador ─1:N─ Aluno ─1:N─ HistoricoVinculo (também liga a Treinador)
 └─ 1:1 ─ Aluno
Aluno ─1:N─ FichaTreino ─1:N─ DiaTreino ─1:N─ ItemTreino ─N:1─ Exercicio ─N:1─ GrupoMuscular
                              DiaTreino ─N:N─ GrupoMuscular
Aluno ─1:N─ Matricula ─N:1─ Plano
Aluno ─1:N─ Frequencia (registrada por um Usuario)
```

Acessos úteis (nomes dos relacionamentos):

| De | Para | Como |
|---|---|---|
| usuário logado | seu registro | `request.user.aluno`, `request.user.treinador` |
| treinador | seus alunos | `treinador.alunos.all()` |
| aluno | treinador atual | `aluno.treinador` (pode ser `None`) |
| aluno | histórico | `aluno.vinculos.all()` |
| aluno | fichas | `aluno.fichas.all()` |
| ficha | dias | `ficha.dias.all()` |
| dia | exercícios do dia | `dia.itens.all()` (ordenados por `ordem`) |
| dia | grupos do dia | `dia.grupos_musculares.all()` |
| exercício | grupo | `exercicio.grupo_muscular` |
| aluno | matrículas / presenças | `aluno.matriculas.all()`, `aluno.frequencias.all()` |

## 4. Quem garante cada regra

**O banco já impede** (qualquer tentativa gera erro de integridade):
- e-mail, CPF, CREF e nome de grupo muscular únicos;
- no máximo **uma ficha ativa** por aluno;
- **um dia da semana** por ficha;
- **uma presença** por aluno por dia;
- **um vínculo aberto** (sem `data_fim`) por aluno;
- apagar algo em uso: quase todas as chaves são `PROTECT`. As exceções são em cascata: apagar uma
  ficha apaga seus dias e itens, e apagar um aluno apagaria seu histórico de vínculos. Mesmo assim,
  não exclua registros, **inative**
  (`usuario.is_active = False`, `exercicio.ativo = False`, matrícula `CANCELADA`, ficha `HISTORICO`).

**O código dos models já oferece** (use em vez de reescrever a regra):

| Quando precisar de... | Use |
|---|---|
| trocar, definir ou remover o treinador de um aluno | `aluno.trocar_treinador(treinador_ou_None)`. Grava o histórico e é o único caminho correto |
| saber se o aluno pode acessar o sistema (RN01) | `aluno.tem_matricula_vigente()` |
| listar matrículas em vigor | `Matricula.objects.vigentes()` |
| situação de uma matrícula considerando a data | `matricula.situacao_efetiva` (`VENCIDA` é calculada, não digitada) |
| avisos de validade da ficha | `ficha.dias_para_vencer()` e `ficha.esta_vencida()` |
| proteger uma view por perfil | `@perfil_required(Usuario.Perfil.TREINADOR)` |

**Fica para as views e formulários** (ainda não existe):
- Permissão por dono: o treinador só enxerga os **seus** alunos e fichas. Busque sempre pela
  cadeia do dono, por exemplo `get_object_or_404(Aluno, pk=pk, treinador=request.user.treinador)`,
  nunca só pelo `pk`. Quem edita a ficha é o treinador **atual** do aluno
  (`aluno.treinador`), e não `ficha.treinador`, que guarda apenas quem a criou.
- **Renovar ficha (RF10):** a ficha anterior precisa virar `HISTORICO` **antes** de criar a nova,
  tudo dentro de `transaction.atomic()`. Do contrário, a regra de uma ficha ativa dá erro.
- **Cadastro de aluno/treinador:** criar `Usuario` e `Aluno`/`Treinador` juntos na mesma
  transação, com o `perfil` correto. Um usuário com perfil e sem o registro correspondente
  quebra `request.user.aluno`.
- Validar formato de CPF e exigir o consentimento LGPD no cadastro do aluno.
- Bloquear as telas do aluno quando `tem_matricula_vigente()` for falso (RN01).
- Exercícios de uma ficha vêm do catálogo; mostre só `Exercicio` com `ativo=True`.
- Administradores criados pelas telas precisam de `is_staff=True` para entrar em `/admin/`.
- `LOGIN_URL` está definido como `/entrar/`: é para essa rota que `perfil_required` envia quem não
  está logado. Crie a tela de login nela (ou altere `LOGIN_URL` em `config/settings.py`).
- A validade padrão de uma ficha nova é de 45 dias (`VALIDADE_PADRAO_DIAS` em `treinos/models.py`),
  editável pelo treinador.

## 5. Painel admin (`/admin/`)

Todos os models estão registrados. Particularidades: o treinador do aluno pode ser alterado
no admin, mas a troca passa por `trocar_treinador()` e gera histórico; `HistoricoVinculo` é
somente consulta; os grupos musculares de um dia são escolhidos em caixa dupla.

## 6. Migrations

- Não edite migrations existentes. Mudou um model? Rode `python manage.py makemigrations`.
- Há um teste que falha se um model for alterado sem a migration correspondente.
- Combine com o grupo quem gera migrations, para evitar duas migrations com o mesmo número.
- Antes de migrar um banco com dados, faça cópia do `db.sqlite3`.

## 7. Testes

`python manage.py test` roda tudo (incluindo a migration dos grupos musculares e a abertura de
todas as telas do admin). Para criar dados nos seus testes, use `accounts/fabricas.py`
(`criar_treinador()`, `criar_aluno()`).
