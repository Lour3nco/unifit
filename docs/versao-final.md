# Versão final (1.1.0): entrega e apresentação

## Checklist antes de entregar
- [ ] **Banco:** migrações `009` a `014` aplicadas no Supabase. As de 010 a 014 já estão no banco real desde
      16/11 a 04/12/2026. Depois, regenere o `schema.sql` com `python exportar_schema.py`.
- [ ] **`.env` do servidor:**
  - `JWT_SECRET` com 32+ caracteres;
  - `FRONTEND_URL` com o endereço público (os links de e-mail usam ele);
  - SMTP configurado;
  - `DOCS_ATIVO=false` em produção.
- [ ] **Senha do banco** trocada por uma aleatória longa (risco R4 em `seguranca.md`).
- [ ] **Dependências:** `python -m pip install -r requirements.txt` no backend e `npm install` no frontend.
- [ ] **Testes:**
  - `python -m pytest` em `backend`. É lento: usa o banco remoto.
  - `npm test` em `frontend`.
- [ ] **Auditoria de dependências:** `npm audit` e `pip-audit -r requirements.txt` sem vulnerabilidades.
- [ ] **Commits** por funcionalidade (sugestão de divisão na conversa) e tag `v1.1.0`.
- [ ] **Docker:** `docker compose up --build`. O build baixa o modelo de pose do MediaPipe.

## Contas para a demonstração
Crie com `python criar_admin.py` (administrador) e pela tela de Usuários. Não versione senhas.
- Um **administrador**, uma **recepcionista** e um **instrutor**.
- Dois **alunos**: um em dia e um com mensalidade em atraso (para mostrar o bloqueio).

## Roteiro da demonstração (cerca de 15 minutos)
1. **Login e perfis (1 min):** abas Aluno/Equipe, Manter conectado, menu diferente por perfil.
2. **Recepção (3 min):**
   1. cadastra aluno com plano;
   2. o aluno faz o **primeiro acesso** pelo link;
   3. **check-in** no balcão do aluno em atraso, com o aviso de cobrança.
3. **Aluno (3 min):**
   1. **Início**;
   2. **Pagamentos**, com o aviso de vencimento e o "Informar pagamento";
   3. **reserva de aula** e check-in da aula;
   4. bloqueio quando há atraso;
   5. **Meu perfil**, com foto e troca de senha.
4. **Financeiro (2 min):**
   1. confirma o pagamento informado;
   2. reabre uma mensalidade;
   3. **Histórico** (auditoria);
   4. **Exportar CSV**.
5. **Instrutor (3 min):**
   1. **análise de postura** num vídeo de agachamento de lado;
   2. mostrar as repetições, os alertas e a imagem do esqueleto;
   3. **Sua avaliação** e a **calibração**.
6. **Administrador (3 min):**
   1. **Dashboard** (aulas de hoje, risco de evasão);
   2. **Relatórios** e **Exportar PDF**;
   3. **Auditoria** com filtros.

Plano B, se a internet falhar: o sistema roda localmente, mas depende do banco no Supabase. Tenha prints de cada
passo em `docs/sprint07_prints/`.

## Documentos de apoio
- `docs/seguranca.md`: testes de segurança e riscos restantes.
- `docs/postura.md`: análise de postura (etapas 1 a 3).
- `docs/perfil.md`, `docs/primeiro-acesso.md`, `docs/melhorias-sprint07.md`, `docs/proximos-passos-sprint06.md`.
