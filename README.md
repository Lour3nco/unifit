# UniFit

Sistema de gestão de academia com previsão de evasão e análise de postura por vídeo.

**Versão 1.1.0** · React + Vite · FastAPI · PostgreSQL (Supabase) · PyTorch · MediaPipe

Novidades da versão em [CHANGELOG.md](CHANGELOG.md); entrega e roteiro da apresentação em
[docs/versao-final.md](docs/versao-final.md).

## Como rodar

Copie `.env.example` para `.env` e preencha a senha do banco e o `JWT_SECRET`.

Backend:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python criar_admin.py
python -m uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Acesse http://localhost:5173. A documentação da API fica em http://localhost:8000/docs.

## Produção (Docker)

```bash
docker compose up --build
```

Site e API em http://localhost:8080 (a API em `/api`, servida pelo nginx junto com o frontend já compilado).

## Testes

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest
```

Os testes rodam num schema temporário (`unifit_teste_xxxx`) no Postgres do `.env`, criado a partir de
`banco/schema.sql` e apagado no final; o schema `unifit` não é tocado. Para usar outro servidor, defina
`TEST_DB_HOST`, `TEST_DB_PORT`, `TEST_DB_NAME`, `TEST_DB_USER` e `TEST_DB_PASSWORD`.

Vídeos de referência da análise de postura (opcional): `python baixar_videos_referencia.py`.

Frontend (Vitest + Testing Library):

```bash
cd frontend
npm test
```

## Perfis

- **Aluno**: dados, pagamentos, check-in e treinos
- **Recepção**: alunos, matrículas, financeiro, aulas e check-in
- **Instrutor**: treinos, aulas e análise de postura
- **Administrador**: tudo, mais relatórios, usuários e auditoria
- **Todos**: Meu perfil (foto, dados, e-mail e senha), no card do usuário no rodapé do menu

## Banco

A estrutura está em `backend/banco/schema.sql` e as alterações em `backend/banco/0NN_*.sql` (até a `014`).
Rode cada migração nova no SQL Editor do Supabase, em ordem, e depois regenere o `schema.sql`
com `python exportar_schema.py` (os testes montam o banco a partir dele).
