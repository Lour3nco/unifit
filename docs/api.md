# API do UniFit

Referência de todas as rotas da API REST do UniFit. **Gerado por `backend/gerar_doc_api.py`: não edite à mão**
(um teste falha se este arquivo ficar diferente do código).

Com o backend rodando, a mesma referência fica interativa em `/docs` (Swagger, dá para testar as rotas) e `/redoc`.

## Endereço

| Ambiente | Endereço base |
|---|---|
| Desenvolvimento | `http://localhost:8000` (ou `http://localhost:5173/api`, pelo Vite) |
| Produção (Docker) | `http://<servidor>:8080/api` (nginx) |

Todas as rotas recebem e devolvem JSON (`Content-Type: application/json`), exceto o envio de arquivos
(`multipart/form-data`: foto do perfil e vídeo da postura) e as exportações em CSV.

## Autenticação

São três formas de se identificar:

| Forma | Como enviar | Para quem |
|---|---|---|
| Token de sessão (JWT) | cabeçalho `Authorization: Bearer <token>` | as telas do sistema |
| Chave de API | cabeçalho `X-API-Key: <chave>` | integrações (criada em Meu perfil → Chaves de API) |
| Nenhuma | — | rotas públicas: login, cadastro, recuperação de senha, planos à venda, `/saude` |

**Login:**

```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "ana@exemplo.com", "senha": "minha-senha-forte", "acesso": "equipe", "manter_conectado": false}'
```

```json
{"access_token": "eyJhbGciOi...", "token_type": "bearer",
 "usuario": {"id": 1, "nome": "Ana", "email": "ana@exemplo.com", "perfil": "administrador", "foto_versao": null}}
```

Se a conta tem verificação em duas etapas, a resposta é `{"requer_2fa": true, "desafio": "..."}`: envie o desafio e
o código de 6 dígitos do aplicativo para `POST /auth/login/2fa` e receba o token. O token vale 60 minutos (7 dias com
"manter conectado"; os dois prazos mudam no `.env`). `POST /auth/sair` o invalida na hora; trocar a senha
invalida todos.

**Usando o token:**

```bash
curl http://localhost:8000/alunos?busca=Carla -H "Authorization: Bearer eyJhbGciOi..."
```

Cada rota abaixo diz **quem pode** usá-la. O perfil vale o que está no banco, não o que vem escrito no token.

## Erros

O corpo de erro traz `detail` com a explicação em português (no 422, veja `mensagem`).

| Status | Quando | Exemplo de `detail` |
|---|---|---|
| 400 | regra de negócio | "Esta aula já aconteceu." |
| 401 | sem login, token vencido ou encerrado | "Sessão expirada. Entre novamente." |
| 403 | perfil sem permissão | "Seu perfil não tem acesso a esta função." |
| 404 | registro não existe | "Aluno não encontrado." |
| 409 | duplicado ou estado que não permite | "Já existe um plano com este nome." |
| 422 | dado inválido | `detail` é a lista do Pydantic; `mensagem` traz a frase pronta: "Senha: precisa ter pelo menos 8 caractere(s)." |
| 429 | tentativas demais (login, código do 2FA) | "Muitas tentativas de login. Tente de novo em 5 minuto(s)." |

## Listas paginadas

As listas grandes aceitam `pagina` (começa em 1) e `por_pagina`, e respondem
`{"itens": [...], "total": 120, "pagina": 1, "por_pagina": 20}`.

## Rotas

101 rotas em 16 grupos:

- [Alunos](#alunos) (4)
- [Análise de postura](#análise-de-postura) (5)
- [Área do aluno](#área-do-aluno) (18)
- [Auditoria](#auditoria) (2)
- [Aulas](#aulas) (10)
- [Autenticação](#autenticação) (13)
- [Chaves de API](#chaves-de-api) (3)
- [Check-in](#check-in) (3)
- [Dashboard](#dashboard) (2)
- [Financeiro](#financeiro) (7)
- [Meu perfil](#meu-perfil) (10)
- [Planos e matrículas](#planos-e-matrículas) (6)
- [Relatórios](#relatórios) (2)
- [Sistema](#sistema) (1)
- [Treinos](#treinos) (11)
- [Usuários](#usuários) (4)

### Alunos

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/alunos` | Página de alunos (busca por nome, e-mail, matrícula ou CPF), com a contagem por situação da busca inteira | administrador, recepcao, instrutor |
| POST | `/alunos` | Novo aluno já matriculado: o número de matrícula é gerado pelo banco | administrador, recepcao |
| GET | `/alunos/exportar.csv` | Todos os alunos da busca e do filtro (não só a página aberta), em CSV para o Excel | administrador, recepcao, instrutor |
| PUT | `/alunos/{aluno_id}` | Alterar | administrador, recepcao |

#### GET `/alunos`

Página de alunos (busca por nome, e-mail, matrícula ou CPF), com a contagem por situação da busca inteira. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `busca` | consulta | texto | não | padrão `""` |
| `situacao` | consulta | `` \| `ativo` \| `pendente` \| `inativo` | não | padrão `""` |
| `pagina` | consulta | inteiro | não | ≥ 1, padrão `1` |
| `por_pagina` | consulta | inteiro | não | ≥ 1, ≤ 100, padrão `20` |

#### POST `/alunos`

Novo aluno já matriculado: o número de matrícula é gerado pelo banco. **Quem pode:** administrador, recepcao. **Resposta:** 201.

**Corpo** (JSON): [AlunoNovoIn](#alunonovoin)

#### GET `/alunos/exportar.csv`

Todos os alunos da busca e do filtro (não só a página aberta), em CSV para o Excel. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `busca` | consulta | texto | não | padrão `""` |
| `situacao` | consulta | `` \| `ativo` \| `pendente` \| `inativo` | não | padrão `""` |

#### PUT `/alunos/{aluno_id}`

Alterar. **Quem pode:** administrador, recepcao. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `aluno_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [AlunoIn](#alunoin)

### Análise de postura

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/postura` | Historico | administrador, instrutor |
| POST | `/postura` | Analisar | administrador, instrutor |
| GET | `/postura/calibracao` | Concordância entre o sistema e os instrutores e o limite sugerido para cada regra (docs/postura.md, etapa 3). Declarada antes de /{sessao_id}, senão "calibracao" seria lido como número de análise | administrador, instrutor |
| GET | `/postura/{sessao_id}` | Detalhe | administrador, instrutor |
| PUT | `/postura/{sessao_id}/avaliacao` | O instrutor diz, para cada repetição, se estava correta ou qual era o erro. Substitui a avaliação anterior | administrador, instrutor |

#### GET `/postura`

Historico. **Quem pode:** administrador, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `aluno_id` | consulta | inteiro | sim |  |

#### POST `/postura`

Analisar. **Quem pode:** administrador, instrutor. **Resposta:** 202.

**Corpo** (`multipart/form-data`): `aluno_id` (inteiro), `exercicio_id` (inteiro), `video` (texto)

#### GET `/postura/calibracao`

Concordância entre o sistema e os instrutores e o limite sugerido para cada regra (docs/postura.md, etapa 3). Declarada antes de /{sessao_id}, senão "calibracao" seria lido como número de análise. **Quem pode:** administrador, instrutor. **Resposta:** 200.

#### GET `/postura/{sessao_id}`

Detalhe. **Quem pode:** administrador, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `sessao_id` | caminho | inteiro | sim |  |

#### PUT `/postura/{sessao_id}/avaliacao`

O instrutor diz, para cada repetição, se estava correta ou qual era o erro. Substitui a avaliação anterior. **Quem pode:** administrador, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `sessao_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [AvaliacaoPosturaIn](#avaliacaoposturain)

### Área do aluno

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/meu/aulas/frequencia` | Minha frequencia | aluno |
| GET | `/meu/aulas/semana` | Minha semana | aluno |
| POST | `/meu/aulas/{aula_id}/reservar` | Reservar aula | aluno |
| POST | `/meu/checkin` | Pelo app: precisa ter plano ativo e estar sem mensalidade em atraso | aluno |
| GET | `/meu/checkins` | Meus checkins | aluno |
| POST | `/meu/checkout` | Fazer checkout | aluno |
| PUT | `/meu/dados` | Salvar dados | aluno |
| GET | `/meu/evolucao` | Minha evolucao | aluno |
| POST | `/meu/matricula` | Assinar plano | aluno |
| POST | `/meu/pagamentos/{pagamento_id}/informar` | O aluno avisa que pagou. Só a recepção dá a baixa (não há gateway de pagamento integrado) | aluno |
| GET | `/meu/planos` | Planos disponiveis | aluno |
| DELETE | `/meu/reservas/{reserva_id}` | Cancelar minha reserva | aluno |
| POST | `/meu/reservas/{reserva_id}/checkin` | Checkin aula | aluno |
| GET | `/meu/resumo` | Resumo | aluno |
| GET | `/meu/sessoes` | Minhas sessoes | aluno |
| DELETE | `/meu/sessoes/{sessao_id}` | Apagar minha sessao | aluno |
| GET | `/meu/treinos` | Meus treinos | aluno |
| POST | `/meu/treinos/{treino_id}/sessoes` | Registrar meu treino | aluno |

#### GET `/meu/aulas/frequencia`

Minha frequencia. **Quem pode:** aluno. **Resposta:** 200.

#### GET `/meu/aulas/semana`

Minha semana. **Quem pode:** aluno. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `data` | consulta | data (AAAA-MM-DD) ou nulo | não |  |

#### POST `/meu/aulas/{aula_id}/reservar`

Reservar aula. **Quem pode:** aluno. **Resposta:** 201.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `aula_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [ReservaIn](#reservain)

#### POST `/meu/checkin`

Pelo app: precisa ter plano ativo e estar sem mensalidade em atraso. **Quem pode:** aluno. **Resposta:** 201.

#### GET `/meu/checkins`

Meus checkins. **Quem pode:** aluno. **Resposta:** 200.

#### POST `/meu/checkout`

Fazer checkout. **Quem pode:** aluno. **Resposta:** 200.

#### PUT `/meu/dados`

Salvar dados. **Quem pode:** aluno. **Resposta:** 200.

**Corpo** (JSON): [DadosAlunoIn](#dadosalunoin)

#### GET `/meu/evolucao`

Minha evolucao. **Quem pode:** aluno. **Resposta:** 200.

#### POST `/meu/matricula`

Assinar plano. **Quem pode:** aluno. **Resposta:** 201.

**Corpo** (JSON): [AssinarPlanoIn](#assinarplanoin)

#### POST `/meu/pagamentos/{pagamento_id}/informar`

O aluno avisa que pagou. Só a recepção dá a baixa (não há gateway de pagamento integrado). **Quem pode:** aluno. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `pagamento_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [PagarIn](#pagarin)

#### GET `/meu/planos`

Planos disponiveis. **Quem pode:** aluno. **Resposta:** 200.

#### DELETE `/meu/reservas/{reserva_id}`

Cancelar minha reserva. **Quem pode:** aluno. **Resposta:** 204, sem corpo.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `reserva_id` | caminho | inteiro | sim |  |

#### POST `/meu/reservas/{reserva_id}/checkin`

Checkin aula. **Quem pode:** aluno. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `reserva_id` | caminho | inteiro | sim |  |

#### GET `/meu/resumo`

Resumo. **Quem pode:** aluno. **Resposta:** 200.

#### GET `/meu/sessoes`

Minhas sessoes. **Quem pode:** aluno. **Resposta:** 200.

#### DELETE `/meu/sessoes/{sessao_id}`

Apagar minha sessao. **Quem pode:** aluno. **Resposta:** 204, sem corpo.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `sessao_id` | caminho | inteiro | sim |  |

#### GET `/meu/treinos`

Meus treinos. **Quem pode:** aluno. **Resposta:** 200.

#### POST `/meu/treinos/{treino_id}/sessoes`

Registrar meu treino. **Quem pode:** aluno. **Resposta:** 201.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `treino_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [SessaoIn](#sessaoin)

### Auditoria

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/auditoria` | Registros do mais recente para o mais antigo. de/ate: dias no fuso da academia, inclusive | administrador |
| GET | `/auditoria/opcoes` | Valores dos filtros da tela: as ações registráveis e quem já aparece na auditoria | administrador |

#### GET `/auditoria`

Registros do mais recente para o mais antigo. de/ate: dias no fuso da academia, inclusive. **Quem pode:** administrador. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `usuario_id` | consulta | inteiro ou nulo | não |  |
| `acao` | consulta | texto ou nulo | não |  |
| `de` | consulta | data (AAAA-MM-DD) ou nulo | não |  |
| `ate` | consulta | data (AAAA-MM-DD) ou nulo | não |  |
| `pagina` | consulta | inteiro | não | ≥ 1, padrão `1` |
| `por_pagina` | consulta | inteiro | não | ≥ 1, ≤ 100, padrão `20` |

#### GET `/auditoria/opcoes`

Valores dos filtros da tela: as ações registráveis e quem já aparece na auditoria. **Quem pode:** administrador. **Resposta:** 200.

### Aulas

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/aulas` | Listar | administrador, recepcao, instrutor |
| POST | `/aulas` | Criar | administrador, recepcao, instrutor |
| GET | `/aulas/performance` | Ver performance | administrador, recepcao, instrutor |
| GET | `/aulas/semana` | Grade semana | administrador, recepcao, instrutor |
| PUT | `/aulas/{aula_id}` | Alterar | administrador, recepcao, instrutor |
| PATCH | `/aulas/{aula_id}` | Arquivar | administrador, recepcao, instrutor |
| GET | `/aulas/{aula_id}/reservas` | Lista reservas | administrador, recepcao, instrutor |
| POST | `/aulas/{aula_id}/reservas` | Reservar para aluno | administrador, recepcao, instrutor |
| PATCH | `/reservas/{reserva_id}` | Presenca | administrador, recepcao, instrutor |
| DELETE | `/reservas/{reserva_id}` | Cancelar reserva | administrador, recepcao, instrutor |

#### GET `/aulas`

Listar. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 200.

#### POST `/aulas`

Criar. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 201.

**Corpo** (JSON): [AulaIn](#aulain)

#### GET `/aulas/performance`

Ver performance. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 200.

#### GET `/aulas/semana`

Grade semana. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `data` | consulta | data (AAAA-MM-DD) ou nulo | não |  |

#### PUT `/aulas/{aula_id}`

Alterar. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `aula_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [AulaIn](#aulain)

#### PATCH `/aulas/{aula_id}`

Arquivar. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `aula_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [AtivoIn](#ativoin)

#### GET `/aulas/{aula_id}/reservas`

Lista reservas. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `aula_id` | caminho | inteiro | sim |  |
| `data` | consulta | data (AAAA-MM-DD) | sim |  |

#### POST `/aulas/{aula_id}/reservas`

Reservar para aluno. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 201.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `aula_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [ReservaIn](#reservain)

#### PATCH `/reservas/{reserva_id}`

Presenca. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `reserva_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [PresencaIn](#presencain)

#### DELETE `/reservas/{reserva_id}`

Cancelar reserva. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 204, sem corpo.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `reserva_id` | caminho | inteiro | sim |  |

### Autenticação

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| POST | `/auth/cadastro` | Cadastro público: cria perfil 'aluno'. O plano é opcional — sem ele, o aluno escolhe no 1º login. Outros perfis só o administrador cria (/usuarios) | público (sem login) |
| POST | `/auth/cadastro-equipe` | Pedido de acesso da equipe (recepção/instrutor). A conta nasce inativa e só entra depois que um administrador aprovar em /usuarios | público (sem login) |
| POST | `/auth/confirmar-email` | Link enviado ao NOVO e-mail (tela "Meu perfil"). Público: pode ser aberto em outro aparelho | público (sem login) |
| POST | `/auth/criar-senha` | Link do primeiro acesso: cria a conta de aluno ligada à ficha e já entra logado | público (sem login) |
| POST | `/auth/esqueci-senha` | Envia o link de troca por e-mail ou SMS. A resposta é sempre a mesma (não revela se a conta existe) e o envio roda depois da resposta, então o tempo também não revela | público (sem login) |
| POST | `/auth/login` | Login | público (sem login) |
| POST | `/auth/login/2fa` | Segunda etapa do login: o desafio (prova da senha certa, 5 minutos) mais o código de 6 dígitos | público (sem login) |
| GET | `/auth/me` | Me | qualquer perfil |
| GET | `/auth/planos` | Planos à venda, para a tela pública de criar conta | público (sem login) |
| POST | `/auth/primeiro-acesso` | Aluno cadastrado pela recepção/administrador recebe o link para criar a senha. A resposta é sempre a mesma e o envio roda depois dela: nem o texto nem o tempo revelam se o e-mail tem cadastro | público (sem login) |
| POST | `/auth/redefinir-senha` | Redefinir senha | público (sem login) |
| POST | `/auth/sair` | Encerra esta sessão no servidor: uma cópia do token (roubada ou esquecida) deixa de valer na hora | qualquer perfil (só token de sessão) |
| POST | `/auth/sair-de-todos` | Encerra as sessões de todos os aparelhos, inclusive esta. As API keys continuam (têm tela própria) | qualquer perfil (só token de sessão) |

#### POST `/auth/cadastro`

Cadastro público: cria perfil 'aluno'. O plano é opcional — sem ele, o aluno escolhe no 1º login. Outros perfis só o administrador cria (/usuarios). **Quem pode:** público (sem login). **Resposta:** 201, [TokenOut](#tokenout).

**Corpo** (JSON): [CadastroAlunoIn](#cadastroalunoin)

#### POST `/auth/cadastro-equipe`

Pedido de acesso da equipe (recepção/instrutor). A conta nasce inativa e só entra depois que um administrador aprovar em /usuarios. **Quem pode:** público (sem login). **Resposta:** 201.

**Corpo** (JSON): [CadastroEquipeIn](#cadastroequipein)

#### POST `/auth/confirmar-email`

Link enviado ao NOVO e-mail (tela "Meu perfil"). Público: pode ser aberto em outro aparelho. **Quem pode:** público (sem login). **Resposta:** 200.

**Corpo** (JSON): [TokenConfirmacaoIn](#tokenconfirmacaoin)

#### POST `/auth/criar-senha`

Link do primeiro acesso: cria a conta de aluno ligada à ficha e já entra logado. **Quem pode:** público (sem login). **Resposta:** 201, [TokenOut](#tokenout).

**Corpo** (JSON): [RedefinirSenhaIn](#redefinirsenhain)

#### POST `/auth/esqueci-senha`

Envia o link de troca por e-mail ou SMS. A resposta é sempre a mesma (não revela se a conta existe) e o envio roda depois da resposta, então o tempo também não revela. **Quem pode:** público (sem login). **Resposta:** 200.

**Corpo** (JSON): [EsqueciSenhaIn](#esquecisenhain)

#### POST `/auth/login`

Login. **Quem pode:** público (sem login). **Resposta:** 200.

**Corpo** (JSON): [LoginIn](#loginin)

#### POST `/auth/login/2fa`

Segunda etapa do login: o desafio (prova da senha certa, 5 minutos) mais o código de 6 dígitos. **Quem pode:** público (sem login). **Resposta:** 200, [TokenOut](#tokenout).

**Corpo** (JSON): [LoginDoisFatoresIn](#logindoisfatoresin)

#### GET `/auth/me`

Me. **Quem pode:** qualquer perfil. **Resposta:** 200, [UsuarioOut](#usuarioout).

#### GET `/auth/planos`

Planos à venda, para a tela pública de criar conta. **Quem pode:** público (sem login). **Resposta:** 200.

#### POST `/auth/primeiro-acesso`

Aluno cadastrado pela recepção/administrador recebe o link para criar a senha. A resposta é sempre a mesma e o envio roda depois dela: nem o texto nem o tempo revelam se o e-mail tem cadastro. **Quem pode:** público (sem login). **Resposta:** 200.

**Corpo** (JSON): [PrimeiroAcessoIn](#primeiroacessoin)

#### POST `/auth/redefinir-senha`

Redefinir senha. **Quem pode:** público (sem login). **Resposta:** 200.

**Corpo** (JSON): [RedefinirSenhaIn](#redefinirsenhain)

#### POST `/auth/sair`

Encerra esta sessão no servidor: uma cópia do token (roubada ou esquecida) deixa de valer na hora. **Quem pode:** qualquer perfil (só token de sessão). **Resposta:** 204, sem corpo.

#### POST `/auth/sair-de-todos`

Encerra as sessões de todos os aparelhos, inclusive esta. As API keys continuam (têm tela própria). **Quem pode:** qualquer perfil (só token de sessão). **Resposta:** 204, sem corpo.

### Chaves de API

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/minhas-chaves` | Listar | administrador, recepcao, instrutor |
| POST | `/minhas-chaves` | Cria a chave e devolve o valor completo UMA ÚNICA VEZ (campo "chave"). Guarde-o com segurança | administrador, recepcao, instrutor |
| DELETE | `/minhas-chaves/{chave_id}` | Revogar | administrador, recepcao, instrutor |

#### GET `/minhas-chaves`

Listar. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 200.

#### POST `/minhas-chaves`

Cria a chave e devolve o valor completo UMA ÚNICA VEZ (campo "chave"). Guarde-o com segurança. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 201.

**Corpo** (JSON): [ApiKeyCriarIn](#apikeycriarin)

#### DELETE `/minhas-chaves/{chave_id}`

Revogar. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 204, sem corpo.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `chave_id` | caminho | inteiro | sim |  |

### Check-in

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| POST | `/checkins` | Exige plano ativo. Com mensalidade em atraso entra, mas volta um "aviso" para a recepção | administrador, recepcao |
| GET | `/checkins/hoje` | De hoje | administrador, recepcao |
| POST | `/checkins/saida` | Saida | administrador, recepcao |

#### POST `/checkins`

Exige plano ativo. Com mensalidade em atraso entra, mas volta um "aviso" para a recepção. **Quem pode:** administrador, recepcao. **Resposta:** 201.

**Corpo** (JSON): [AlunoIdIn](#alunoidin)

#### GET `/checkins/hoje`

De hoje. **Quem pode:** administrador, recepcao. **Resposta:** 200.

#### POST `/checkins/saida`

Saida. **Quem pode:** administrador, recepcao. **Resposta:** 200.

**Corpo** (JSON): [AlunoIdIn](#alunoidin)

### Dashboard

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/dashboard` | Dashboard | administrador, recepcao, instrutor |
| GET | `/dashboard/benchmark` | Benchmark | administrador, instrutor |

#### GET `/dashboard`

Dashboard. **Quem pode:** administrador, recepcao, instrutor. **Resposta:** 200, [DashboardOut](#dashboardout).

#### GET `/dashboard/benchmark`

Benchmark. **Quem pode:** administrador, instrutor. **Resposta:** 200.

### Financeiro

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/pagamentos` | mes no formato AAAA-MM filtra pelo vencimento. situacao=informado: o aluno disse que pagou e falta confirmar | administrador, recepcao |
| GET | `/pagamentos/exportar.csv` | Todas as mensalidades do filtro (não só a página aberta), em CSV para o Excel | administrador, recepcao |
| POST | `/pagamentos/{pagamento_id}/baixa` | Recebimento no balcão (exemplo: não há integração com banco ou maquininha) | administrador, recepcao |
| POST | `/pagamentos/{pagamento_id}/cancelar` | Cancelar | administrador, recepcao |
| GET | `/pagamentos/{pagamento_id}/historico` | Quem deu baixa, reabriu, recusou o informe ou cancelou a mensalidade, e quando | administrador, recepcao |
| POST | `/pagamentos/{pagamento_id}/reabrir` | Desfaz baixa ou cancelamento feito por engano (recepção e administrador) | administrador, recepcao |
| POST | `/pagamentos/{pagamento_id}/recusar-informe` | O aluno informou o pagamento, mas ele não foi encontrado: a mensalidade volta a ser cobrança normal | administrador, recepcao |

#### GET `/pagamentos`

mes no formato AAAA-MM filtra pelo vencimento. situacao=informado: o aluno disse que pagou e falta confirmar. **Quem pode:** administrador, recepcao. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `situacao` | consulta | `` \| `pendente` \| `atrasado` \| `pago` \| `cancelado` \| `informado` | não | padrão `""` |
| `mes` | consulta | texto | não | padrão `""` |
| `busca` | consulta | texto | não | padrão `""` |
| `pagina` | consulta | inteiro | não | ≥ 1, padrão `1` |
| `por_pagina` | consulta | inteiro | não | ≥ 1, ≤ 100, padrão `20` |

#### GET `/pagamentos/exportar.csv`

Todas as mensalidades do filtro (não só a página aberta), em CSV para o Excel. **Quem pode:** administrador, recepcao. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `situacao` | consulta | `` \| `pendente` \| `atrasado` \| `pago` \| `cancelado` \| `informado` | não | padrão `""` |
| `mes` | consulta | texto | não | padrão `""` |
| `busca` | consulta | texto | não | padrão `""` |

#### POST `/pagamentos/{pagamento_id}/baixa`

Recebimento no balcão (exemplo: não há integração com banco ou maquininha). **Quem pode:** administrador, recepcao. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `pagamento_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [BaixaIn](#baixain)

#### POST `/pagamentos/{pagamento_id}/cancelar`

Cancelar. **Quem pode:** administrador, recepcao. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `pagamento_id` | caminho | inteiro | sim |  |

#### GET `/pagamentos/{pagamento_id}/historico`

Quem deu baixa, reabriu, recusou o informe ou cancelou a mensalidade, e quando. **Quem pode:** administrador, recepcao. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `pagamento_id` | caminho | inteiro | sim |  |

#### POST `/pagamentos/{pagamento_id}/reabrir`

Desfaz baixa ou cancelamento feito por engano (recepção e administrador). **Quem pode:** administrador, recepcao. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `pagamento_id` | caminho | inteiro | sim |  |

#### POST `/pagamentos/{pagamento_id}/recusar-informe`

O aluno informou o pagamento, mas ele não foi encontrado: a mensalidade volta a ser cobrança normal. **Quem pode:** administrador, recepcao. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `pagamento_id` | caminho | inteiro | sim |  |

### Meu perfil

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/perfil` | Ver | qualquer perfil |
| PUT | `/perfil` | Salvar | qualquer perfil |
| POST | `/perfil/dois-fatores/ativar` | Ativar dois fatores | qualquer perfil |
| POST | `/perfil/dois-fatores/desativar` | Desativar dois fatores | qualquer perfil |
| POST | `/perfil/dois-fatores/iniciar` | Gera o segredo e o endereço do QR code. Só liga depois de /ativar com um código certo | qualquer perfil |
| POST | `/perfil/email` | Trocar email | qualquer perfil |
| GET | `/perfil/foto` | A própria foto (WebP). Pede login, então o app busca com o token e mostra como blob | qualquer perfil |
| PUT | `/perfil/foto` | Enviar foto | qualquer perfil |
| DELETE | `/perfil/foto` | Apagar foto | qualquer perfil |
| POST | `/perfil/senha` | Troca a senha e devolve um token novo para ESTE aparelho; os outros aparelhos saem (S3) | qualquer perfil |

#### GET `/perfil`

Ver. **Quem pode:** qualquer perfil. **Resposta:** 200.

#### PUT `/perfil`

Salvar. **Quem pode:** qualquer perfil. **Resposta:** 200.

**Corpo** (JSON): [PerfilIn](#perfilin)

#### POST `/perfil/dois-fatores/ativar`

Ativar dois fatores. **Quem pode:** qualquer perfil. **Resposta:** 200.

**Corpo** (JSON): [CodigoDoisFatoresIn](#codigodoisfatoresin)

#### POST `/perfil/dois-fatores/desativar`

Desativar dois fatores. **Quem pode:** qualquer perfil. **Resposta:** 200.

**Corpo** (JSON): [DesligarDoisFatoresIn](#desligardoisfatoresin)

#### POST `/perfil/dois-fatores/iniciar`

Gera o segredo e o endereço do QR code. Só liga depois de /ativar com um código certo. **Quem pode:** qualquer perfil. **Resposta:** 200.

#### POST `/perfil/email`

Trocar email. **Quem pode:** qualquer perfil. **Resposta:** 200.

**Corpo** (JSON): [TrocarEmailIn](#trocaremailin)

#### GET `/perfil/foto`

A própria foto (WebP). Pede login, então o app busca com o token e mostra como blob. **Quem pode:** qualquer perfil. **Resposta:** 200.

#### PUT `/perfil/foto`

Enviar foto. **Quem pode:** qualquer perfil. **Resposta:** 200.

**Corpo** (`multipart/form-data`): `foto` (texto)

#### DELETE `/perfil/foto`

Apagar foto. **Quem pode:** qualquer perfil. **Resposta:** 200.

#### POST `/perfil/senha`

Troca a senha e devolve um token novo para ESTE aparelho; os outros aparelhos saem (S3). **Quem pode:** qualquer perfil. **Resposta:** 200.

**Corpo** (JSON): [TrocarSenhaIn](#trocarsenhain)

### Planos e matrículas

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/matriculas` | Listar matriculas | administrador, recepcao |
| POST | `/matriculas` | Nova matricula | administrador, recepcao |
| PATCH | `/matriculas/{matricula_id}` | Trancar, cancelar, encerrar ou reativar. Cancelar/encerrar cancela as mensalidades em aberto | administrador, recepcao |
| GET | `/planos` | Listar planos | administrador, recepcao |
| POST | `/planos` | Criar plano | administrador |
| PUT | `/planos/{plano_id}` | Mudar o valor não altera cobranças já geradas, só as próximas matrículas | administrador |

#### GET `/matriculas`

Listar matriculas. **Quem pode:** administrador, recepcao. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `situacao` | consulta | `` \| `ativa` \| `vencida` \| `trancada` \| `cancelada` \| `encerrada` | não | padrão `""` |
| `busca` | consulta | texto | não | padrão `""` |
| `pagina` | consulta | inteiro | não | ≥ 1, padrão `1` |
| `por_pagina` | consulta | inteiro | não | ≥ 1, ≤ 100, padrão `20` |

#### POST `/matriculas`

Nova matricula. **Quem pode:** administrador, recepcao. **Resposta:** 201.

**Corpo** (JSON): [MatriculaIn](#matriculain)

#### PATCH `/matriculas/{matricula_id}`

Trancar, cancelar, encerrar ou reativar. Cancelar/encerrar cancela as mensalidades em aberto. **Quem pode:** administrador, recepcao. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `matricula_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [MatriculaStatusIn](#matriculastatusin)

#### GET `/planos`

Listar planos. **Quem pode:** administrador, recepcao. **Resposta:** 200.

#### POST `/planos`

Criar plano. **Quem pode:** administrador. **Resposta:** 201.

**Corpo** (JSON): [PlanoIn](#planoin)

#### PUT `/planos/{plano_id}`

Mudar o valor não altera cobranças já geradas, só as próximas matrículas. **Quem pode:** administrador. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `plano_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [PlanoIn](#planoin)

### Relatórios

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/relatorios` | Relatorio | administrador |
| POST | `/relatorios/evasao` | Roda a rede de evasão (ai/churn.py) para cada aluno com plano vigente e grava em previsoes_evasao | administrador |

#### GET `/relatorios`

Relatorio. **Quem pode:** administrador. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `meses` | consulta | inteiro | não | ≥ 1, ≤ 24, padrão `6` |

#### POST `/relatorios/evasao`

Roda a rede de evasão (ai/churn.py) para cada aluno com plano vigente e grava em previsoes_evasao. **Quem pode:** administrador. **Resposta:** 200.

### Sistema

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/saude` | Saude | público (sem login) |

#### GET `/saude`

Saude. **Quem pode:** público (sem login). **Resposta:** 200.

### Treinos

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/evolucao` | Ver evolucao | administrador, instrutor |
| GET | `/exercicios` | Listar exercicios | administrador, instrutor |
| POST | `/exercicios` | Criar exercicio | administrador, instrutor |
| PUT | `/exercicios/{exercicio_id}` | Alterar exercicio | administrador, instrutor |
| GET | `/sessoes` | Listar sessoes | administrador, instrutor |
| DELETE | `/sessoes/{sessao_id}` | Apagar sessao | administrador, instrutor |
| GET | `/treinos` | Listar treinos | administrador, instrutor |
| POST | `/treinos` | Criar treino | administrador, instrutor |
| PUT | `/treinos/{treino_id}` | Alterar treino | administrador, instrutor |
| PATCH | `/treinos/{treino_id}` | ativo=false arquiva (o aluno deixa de ver); true reativa | administrador, instrutor |
| POST | `/treinos/{treino_id}/sessoes` | Registrar execucao | administrador, instrutor |

#### GET `/evolucao`

Ver evolucao. **Quem pode:** administrador, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `aluno_id` | consulta | inteiro | sim |  |

#### GET `/exercicios`

Listar exercicios. **Quem pode:** administrador, instrutor. **Resposta:** 200.

#### POST `/exercicios`

Criar exercicio. **Quem pode:** administrador, instrutor. **Resposta:** 201.

**Corpo** (JSON): [ExercicioIn](#exercicioin)

#### PUT `/exercicios/{exercicio_id}`

Alterar exercicio. **Quem pode:** administrador, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `exercicio_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [ExercicioIn](#exercicioin)

#### GET `/sessoes`

Listar sessoes. **Quem pode:** administrador, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `aluno_id` | consulta | inteiro | sim |  |

#### DELETE `/sessoes/{sessao_id}`

Apagar sessao. **Quem pode:** administrador, instrutor. **Resposta:** 204, sem corpo.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `sessao_id` | caminho | inteiro | sim |  |

#### GET `/treinos`

Listar treinos. **Quem pode:** administrador, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `aluno_id` | consulta | inteiro | sim |  |

#### POST `/treinos`

Criar treino. **Quem pode:** administrador, instrutor. **Resposta:** 201.

**Corpo** (JSON): [TreinoIn](#treinoin)

#### PUT `/treinos/{treino_id}`

Alterar treino. **Quem pode:** administrador, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `treino_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [TreinoIn](#treinoin)

#### PATCH `/treinos/{treino_id}`

ativo=false arquiva (o aluno deixa de ver); true reativa. **Quem pode:** administrador, instrutor. **Resposta:** 200.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `treino_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [AtivoIn](#ativoin)

#### POST `/treinos/{treino_id}/sessoes`

Registrar execucao. **Quem pode:** administrador, instrutor. **Resposta:** 201.

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `treino_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [SessaoIn](#sessaoin)

### Usuários

| Método | Rota | O que faz | Quem pode |
|---|---|---|---|
| GET | `/usuarios` | Listar | administrador |
| POST | `/usuarios` | Criar | administrador |
| PATCH | `/usuarios/{usuario_id}` | Aprovar/desativar conta e trocar o perfil | administrador |
| DELETE | `/usuarios/{usuario_id}/dois-fatores` | Para quem perdeu o celular do aplicativo autenticador. Fica registrado na auditoria | administrador |

#### GET `/usuarios`

Listar. **Quem pode:** administrador. **Resposta:** 200, lista de [UsuarioListaOut](#usuariolistaout).

#### POST `/usuarios`

Criar. **Quem pode:** administrador. **Resposta:** 201, [UsuarioListaOut](#usuariolistaout).

**Corpo** (JSON): [UsuarioCriarIn](#usuariocriarin)

#### PATCH `/usuarios/{usuario_id}`

Aprovar/desativar conta e trocar o perfil. **Quem pode:** administrador. **Resposta:** 200, [UsuarioListaOut](#usuariolistaout).

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `usuario_id` | caminho | inteiro | sim |  |

**Corpo** (JSON): [UsuarioAlterarIn](#usuarioalterarin)

#### DELETE `/usuarios/{usuario_id}/dois-fatores`

Para quem perdeu o celular do aplicativo autenticador. Fica registrado na auditoria. **Quem pode:** administrador. **Resposta:** 200, [UsuarioListaOut](#usuariolistaout).

| Parâmetro | Onde | Tipo | Obrigatório | Regras |
|---|---|---|---|---|
| `usuario_id` | caminho | inteiro | sim |  |

## Modelos

Campos dos corpos enviados e das respostas.

### AlunoIdIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `aluno_id` | inteiro | sim |  |

### AlunoIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `cpf` | texto ou nulo | não |  |
| `data_nascimento` | data (AAAA-MM-DD) ou nulo | não |  |
| `sexo` | `M` \| `F` \| `O` ou nulo | não |  |
| `telefone` | texto ou nulo | não | máx. 20 caracteres |
| `altura_cm` | número ou nulo | não | ≥ 50, ≤ 260 |
| `peso_kg` | número ou nulo | não | ≥ 20, ≤ 400 |
| `nome` | texto | sim | mín. 2 caracteres, máx. 120 caracteres |
| `email` | e-mail ou nulo | não |  |

### AlunoNovoIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `cpf` | texto ou nulo | não |  |
| `data_nascimento` | data (AAAA-MM-DD) ou nulo | não |  |
| `sexo` | `M` \| `F` \| `O` ou nulo | não |  |
| `telefone` | texto ou nulo | não | máx. 20 caracteres |
| `altura_cm` | número ou nulo | não | ≥ 50, ≤ 260 |
| `peso_kg` | número ou nulo | não | ≥ 20, ≤ 400 |
| `nome` | texto | sim | mín. 2 caracteres, máx. 120 caracteres |
| `email` | e-mail ou nulo | não |  |
| `plano_id` | inteiro | sim |  |
| `data_inicio` | data (AAAA-MM-DD) ou nulo | não |  |

### AlunoRisco

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `id` | inteiro | sim |  |
| `nome` | texto | sim |  |
| `probabilidade` | inteiro | sim |  |
| `motivo` | texto | sim |  |

### ApiKeyCriarIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `nome` | texto | sim | mín. 2 caracteres, máx. 80 caracteres |
| `expira_em` | data (AAAA-MM-DD) ou nulo | não |  |

### AssinarPlanoIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `plano_id` | inteiro | sim |  |

### AtivoIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `ativo` | sim/não | sim |  |

### AulaIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `nome` | texto | sim | mín. 2 caracteres, máx. 80 caracteres |
| `instrutor_id` | inteiro ou nulo | não |  |
| `dia_semana` | inteiro | sim | ≥ 0, ≤ 6 |
| `hora_inicio` | hora (HH:MM) | sim |  |
| `hora_fim` | hora (HH:MM) | sim |  |
| `capacidade` | inteiro | sim | ≥ 1, ≤ 200 |

### AvaliacaoPosturaIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `repeticoes` | lista de [RepeticaoAvaliadaIn](#repeticaoavaliadain) | sim |  |

### BaixaIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `forma` | `pix` \| `cartao` \| `boleto` \| `dinheiro` | sim |  |

### Body_analisar_postura_post

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `aluno_id` | inteiro | sim |  |
| `exercicio_id` | inteiro | sim |  |
| `video` | texto | sim |  |

### Body_enviar_foto_perfil_foto_put

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `foto` | texto | sim |  |

### CadastroAlunoIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `nome` | texto | sim | mín. 2 caracteres, máx. 120 caracteres |
| `email` | e-mail | sim |  |
| `senha` | texto | sim | mín. 8 caracteres, máx. 72 caracteres |
| `plano_id` | inteiro ou nulo | não |  |
| `cpf` | texto | sim |  |

### CadastroEquipeIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `nome` | texto | sim | mín. 2 caracteres, máx. 120 caracteres |
| `email` | e-mail | sim |  |
| `senha` | texto | sim | mín. 8 caracteres, máx. 72 caracteres |
| `perfil` | `recepcao` \| `instrutor` | sim |  |

### CheckinDia

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `dia` | texto | sim |  |
| `total` | inteiro | sim |  |

### CodigoDoisFatoresIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `codigo` | texto | sim | mín. 6 caracteres, máx. 10 caracteres |

### DadosAlunoIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `cpf` | texto ou nulo | não |  |
| `data_nascimento` | data (AAAA-MM-DD) ou nulo | não |  |
| `sexo` | `M` \| `F` \| `O` ou nulo | não |  |
| `telefone` | texto ou nulo | não | máx. 20 caracteres |
| `altura_cm` | número ou nulo | não | ≥ 50, ≤ 260 |
| `peso_kg` | número ou nulo | não | ≥ 20, ≤ 400 |

### DashboardOut

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `alunos_ativos` | inteiro | sim |  |
| `receita_mes` | número | sim |  |
| `inadimplencia_pct` | número | sim |  |
| `pagamentos_atrasados` | inteiro | sim |  |
| `checkins_hoje` | inteiro | sim |  |
| `checkins_por_dia` | lista de [CheckinDia](#checkindia) | sim |  |
| `alunos_em_risco` | lista de [AlunoRisco](#alunorisco) | sim |  |
| `dispositivo_ia` | texto | sim |  |
| `benchmark_ativo` | sim/não | não | padrão `false` |
| `aulas_hoje` | inteiro | não | padrão `0` |
| `reservas_aulas_hoje` | inteiro | não | padrão `0` |
| `ocupacao_aulas_hoje_pct` | inteiro | não | padrão `0` |

### DesafioDoisFatoresOut

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `requer_2fa` | `true` | não | padrão `true` |
| `desafio` | texto | sim |  |

### DesligarDoisFatoresIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `senha_atual` | texto | sim | máx. 200 caracteres |
| `codigo` | texto | sim | mín. 6 caracteres, máx. 10 caracteres |

### EsqueciSenhaIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `email` | e-mail ou nulo | não |  |
| `telefone` | texto ou nulo | não | máx. 20 caracteres |

### ExercicioIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `nome` | texto | sim | mín. 2 caracteres, máx. 120 caracteres |
| `grupo_muscular` | texto ou nulo | não | máx. 60 caracteres |
| `descricao` | texto ou nulo | não | máx. 2000 caracteres |

### LoginDoisFatoresIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `desafio` | texto | sim | máx. 1000 caracteres |
| `codigo` | texto | sim | mín. 6 caracteres, máx. 10 caracteres |

### LoginIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `email` | e-mail | sim |  |
| `senha` | texto | sim |  |
| `acesso` | `aluno` \| `equipe` ou nulo | não |  |
| `manter_conectado` | sim/não | não | padrão `false` |

### MatriculaIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `aluno_id` | inteiro | sim |  |
| `plano_id` | inteiro | sim |  |
| `data_inicio` | data (AAAA-MM-DD) ou nulo | não |  |

### MatriculaStatusIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `status` | `ativa` \| `trancada` \| `cancelada` \| `encerrada` | sim |  |

### PagarIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `forma` | `pix` \| `cartao` \| `boleto` | sim |  |

### PerfilIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `cpf` | texto ou nulo | não |  |
| `data_nascimento` | data (AAAA-MM-DD) ou nulo | não |  |
| `sexo` | `M` \| `F` \| `O` ou nulo | não |  |
| `telefone` | texto ou nulo | não | máx. 20 caracteres |
| `altura_cm` | número ou nulo | não | ≥ 50, ≤ 260 |
| `peso_kg` | número ou nulo | não | ≥ 20, ≤ 400 |
| `nome` | texto | sim | mín. 2 caracteres, máx. 120 caracteres |

### PlanoIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `nome` | texto | sim | mín. 2 caracteres, máx. 80 caracteres |
| `valor` | número | sim | ≥ 0, ≤ 99999 |
| `duracao_dias` | inteiro | sim | > 0, ≤ 3650 |
| `ativo` | sim/não | não | padrão `true` |

### PresencaIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `presente` | sim/não | sim |  |

### PrimeiroAcessoIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `email` | e-mail | sim |  |

### RedefinirSenhaIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `token` | texto | sim | mín. 20 caracteres, máx. 200 caracteres |
| `senha` | texto | sim | mín. 8 caracteres, máx. 72 caracteres |

### RepeticaoAvaliadaIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `repeticao` | inteiro | sim | ≥ 1 |
| `correta` | sim/não | sim |  |
| `problema` | texto ou nulo | não |  |

### ReservaIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `data` | data (AAAA-MM-DD) | sim |  |
| `aluno_id` | inteiro ou nulo | não |  |

### SessaoIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `treino_id` | inteiro | sim |  |
| `data` | data (AAAA-MM-DD) ou nulo | não |  |
| `observacao` | texto ou nulo | não | máx. 500 caracteres |
| `itens` | lista de [SessaoItemIn](#sessaoitemin) | sim | ao menos 1 item(ns) |

### SessaoItemIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `exercicio_id` | inteiro | sim |  |
| `series` | inteiro ou nulo | não | ≥ 0, ≤ 50 |
| `repeticoes` | inteiro ou nulo | não | ≥ 0, ≤ 500 |
| `carga_kg` | número ou nulo | não | ≥ 0, ≤ 1000 |

### TokenConfirmacaoIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `token` | texto | sim | mín. 20 caracteres, máx. 200 caracteres |

### TokenOut

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `access_token` | texto | sim |  |
| `token_type` | texto | não | padrão `"bearer"` |
| `usuario` | [UsuarioOut](#usuarioout) | sim |  |

### TreinoIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `aluno_id` | inteiro | sim |  |
| `nome` | texto | sim | mín. 2 caracteres, máx. 80 caracteres |
| `objetivo` | texto ou nulo | não | máx. 120 caracteres |
| `itens` | lista de [TreinoItemIn](#treinoitemin) | sim | ao menos 1 item(ns) |

### TreinoItemIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `exercicio_id` | inteiro | sim |  |
| `series` | inteiro | sim | ≥ 1, ≤ 20 |
| `repeticoes` | inteiro | sim | ≥ 1, ≤ 200 |
| `carga_kg` | número ou nulo | não | ≥ 0, ≤ 1000 |
| `descanso_seg` | inteiro ou nulo | não | ≥ 0, ≤ 900 |

### TrocarEmailIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `novo_email` | e-mail | sim |  |
| `senha_atual` | texto | sim | máx. 200 caracteres |

### TrocarSenhaIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `senha_atual` | texto | sim | máx. 200 caracteres |
| `nova_senha` | texto | sim | mín. 8 caracteres, máx. 72 caracteres |

### UsuarioAlterarIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `perfil` | `administrador` \| `recepcao` \| `instrutor` \| `aluno` ou nulo | não |  |
| `ativo` | sim/não ou nulo | não |  |

### UsuarioCriarIn

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `nome` | texto | sim | mín. 2 caracteres, máx. 120 caracteres |
| `email` | e-mail | sim |  |
| `senha` | texto | sim | mín. 8 caracteres, máx. 72 caracteres |
| `perfil` | `administrador` \| `recepcao` \| `instrutor` \| `aluno` | sim |  |

### UsuarioListaOut

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `id` | inteiro | sim |  |
| `nome` | texto | sim |  |
| `email` | texto | sim |  |
| `perfil` | texto | sim |  |
| `foto_versao` | texto ou nulo | não |  |
| `ativo` | sim/não | sim |  |
| `dois_fatores` | sim/não | não | padrão `false` |

### UsuarioOut

| Campo | Tipo | Obrigatório | Regras |
|---|---|---|---|
| `id` | inteiro | sim |  |
| `nome` | texto | sim |  |
| `email` | texto | sim |  |
| `perfil` | texto | sim |  |
| `foto_versao` | texto ou nulo | não |  |
