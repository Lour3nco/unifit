# UniFit

Sistema web de gestão de academia: alunos, planos e matrículas, mensalidades, check-in, aulas com reserva,
fichas de treino, **previsão de evasão** com rede neural e **análise de postura por vídeo**.

**Versão 1.2.0** · React + Vite · FastAPI · PostgreSQL (Supabase) · PyTorch · MediaPipe

Equipe: Lucas Lourenço, Amhos Cezar, Carlos Guilherme e Vitor Lima.

## Funcionalidades

| Perfil | O que faz |
|---|---|
| **Administrador** | Tudo o que os outros fazem, mais relatórios, previsão de evasão, usuários e auditoria |
| **Recepção** | Alunos, planos e matrículas, financeiro (baixa, informe de pagamento), aulas e check-in |
| **Instrutor** | Fichas de treino, aulas (grade e presença) e análise de postura dos alunos |
| **Aluno** | Início, pagamentos (com informe de Pix), reserva de aulas, check-in, treinos e envio de vídeo para análise |
| **Todos** | Meu perfil: foto, dados, e-mail, senha, verificação em duas etapas e "sair de todos os aparelhos". A equipe também cria chaves de API para integrações |

Destaques: login com bloqueio por tentativas e 2FA opcional (aplicativo autenticador), sessões revogáveis no
servidor, trilha de auditoria, paginação e exportação CSV, renovação automática de matrículas e mensalidades
atrasadas, mensagens de erro em português que dizem o campo errado.

## Tecnologias

| Camada | Tecnologia |
|---|---|
| Frontend | React 18, React Router 7, Vite 7, Recharts, Axios |
| Backend | Python, FastAPI, SQLAlchemy 2, Pydantic 2, PyJWT, bcrypt |
| Banco | PostgreSQL 17 no Supabase (schema `unifit`) |
| IA | PyTorch (evasão, usa a GPU se houver), MediaPipe + OpenCV (postura) |
| Testes | pytest (Postgres real, schema temporário), Vitest + Testing Library |
| Produção | Docker Compose: nginx servindo o frontend e repassando `/api` ao backend |

## Estrutura do repositório

```
backend/
  app/
    routers/       rotas da API, uma por módulo (alunos, financeiro, aulas...)
    services/      regras de negócio
    ai/            evasão (churn.py) e postura
    schemas.py     validação dos dados de entrada e saída
  banco/           schema.sql (estrutura final) e migrações 001 a 017
  tests/           testes de integração
  gerar_doc_api.py gera docs/api.md
frontend/
  src/pages/       telas
  src/components/  componentes compartilhados
docs/              documentação (API, segurança, testes, entregas de cada sprint)
docker-compose.yml
```

## Pré-requisitos

- Python 3.11 ou mais novo
- Node.js 20.19 ou mais novo
- Um projeto no Supabase (ou outro PostgreSQL 15 ou mais novo)
- Opcional: GPU NVIDIA com CUDA para a IA de evasão (sem ela, roda na CPU)

## Configuração

Copie `.env.example` para `.env`, na raiz do projeto, e preencha. Os campos principais:

| Variável | Para quê |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | conexão com o banco. Em produção, use o usuário `unifit_app` (veja [Banco de dados](#banco-de-dados)) |
| `JWT_SECRET` | assinatura dos tokens; no mínimo 32 caracteres. Gere com `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `CORS_ORIGINS` | endereços do frontend que podem chamar a API |
| `DOCS_ATIVO` | `true` liga o Swagger em `/docs`; use `false` em produção |
| `SMTP_*`, `TWILIO_*` | envio do link de "esqueci a senha" por e-mail e SMS. Vazios: o link aparece no log do backend |

O `.env` tem senhas: **nunca** o envie para o GitHub (ele já está no `.gitignore`).

## Como rodar (desenvolvimento)

Banco, na primeira vez: no SQL Editor do Supabase, rode `backend/banco/schema.sql` e depois
`backend/banco/016_usuario_backend.sql` (veja [Banco de dados](#banco-de-dados)).

Backend:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python testar_conexao.py        # confere o .env e a conexão com o banco
python criar_admin.py           # cria o primeiro administrador
python -m uvicorn app.main:app --reload --port 8000
```

Frontend, em outro terminal:

```bash
cd frontend
npm install
npm run dev
```

Acesse http://localhost:5173 e entre com o administrador criado. A API responde em http://localhost:8000.

## Produção (Docker)

```bash
docker compose up --build
```

Site e API em http://localhost:8080 (a API em `/api`). Sem GPU NVIDIA, apague o bloco `deploy` do
`docker-compose.yml`. Para HTTPS com domínio próprio, siga [docs/melhorias-sprint08.md](docs/melhorias-sprint08.md).

## API

Referência completa de todas as rotas (métodos, parâmetros, corpos, respostas, quem pode usar, autenticação e
exemplos): **[docs/api.md](docs/api.md)**. Com o backend rodando e `DOCS_ATIVO=true`, a mesma referência fica
interativa em http://localhost:8000/docs.

Resumo da autenticação: `POST /auth/login` devolve um token; envie-o em `Authorization: Bearer <token>`.
Integrações usam uma chave de API no cabeçalho `X-API-Key`.

## Banco de dados

- `backend/banco/schema.sql`: a estrutura final completa (23 tabelas, chaves, índices e RLS), gerada do banco
  real por `python exportar_schema.py`.
- `backend/banco/0NN_*.sql`: o histórico de alterações, de `001` a `017`. Num banco que já existia, rode só as
  que faltam, em ordem, no SQL Editor. Depois de cada uma, regenere o `schema.sql`.
- `016_usuario_backend.sql`: cria o `unifit_app`, usuário com permissão só para ler e alterar linhas (sem
  `DROP`, `ALTER` nem outros schemas). Troque `TROQUE_ESTA_SENHA` antes de rodar e não faça commit da senha.
  Passo a passo em [docs/melhorias-sprint08.md](docs/melhorias-sprint08.md).

## Testes

```bash
cd backend
python -m pip install -r requirements-dev.txt
python -m pytest
```

Os testes criam um schema temporário (`unifit_teste_xxxx`) a partir do `schema.sql`, no banco do `.env`, e o
apagam no final. O schema `unifit` não é tocado. Como precisam criar schemas, rodam com o `postgres`: se o
`.env` usa o `unifit_app`, defina `TEST_DB_USER` e `TEST_DB_PASSWORD` (e, se for outro servidor, `TEST_DB_HOST`,
`TEST_DB_PORT` e `TEST_DB_NAME`).

```bash
cd frontend
npm test
```

O que cada bateria cobre está em [docs/testes-sprint09.md](docs/testes-sprint09.md).

## Documentação

| Documento | Conteúdo |
|---|---|
| [CHANGELOG.md](CHANGELOG.md) | novidades de cada versão |
| [docs/api.md](docs/api.md) | referência da API |
| [docs/seguranca.md](docs/seguranca.md) | testes de segurança e riscos restantes |
| [docs/testes-sprint09.md](docs/testes-sprint09.md) | testes funcionais, de validação e de navegação; registro de bugs |
| [docs/postura.md](docs/postura.md) | como funciona a análise de postura |
| [docs/versao-final.md](docs/versao-final.md) | checklist de entrega e roteiro da apresentação |
