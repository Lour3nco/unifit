-- 016: usuário do banco só para o backend, com o mínimo de permissão (risco R4 da Sprint 08).
-- NÃO é aplicada automaticamente. Passo a passo em docs/melhorias-sprint08.md (seção do usuário do banco).
--
-- Hoje o backend entra como "postgres" (dono de tudo, pode apagar schema, criar função, ler outros schemas).
-- Com este usuário, se a senha do .env vazar ou houver uma injeção de SQL, o estrago fica limitado a ler e
-- alterar LINHAS das tabelas do schema "unifit": nada de DROP, ALTER, CREATE, nem acesso a outros schemas.
--
-- Antes de rodar: troque TROQUE_ESTA_SENHA por uma senha forte (ex.: python -c "import secrets;print(secrets.token_urlsafe(32))").
-- Pode rodar mais de uma vez (a senha é atualizada).

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'unifit_app') THEN
    CREATE ROLE unifit_app LOGIN PASSWORD 'TROQUE_ESTA_SENHA' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
  ELSE
    ALTER ROLE unifit_app LOGIN PASSWORD 'TROQUE_ESTA_SENHA' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
  END IF;
END $$;

-- consultas sem fim e transações esquecidas abertas não seguram o banco
ALTER ROLE unifit_app SET statement_timeout = '30s';
ALTER ROLE unifit_app SET idle_in_transaction_session_timeout = '60s';
ALTER ROLE unifit_app SET search_path = "unifit";

-- só o schema da aplicação; o "public" fica fechado para ele
REVOKE ALL ON SCHEMA public FROM unifit_app;
GRANT USAGE ON SCHEMA "unifit" TO unifit_app;

-- linhas sim, estrutura não (sem TRUNCATE, REFERENCES, TRIGGER)
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA "unifit" TO unifit_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA "unifit" TO unifit_app;
-- funções do schema usadas nas consultas (os tipos enum, como perfil_usuario, já são de uso público)
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA "unifit" TO unifit_app;

-- tabelas criadas pelas próximas migrações (rodadas como postgres) já nascem com as mesmas permissões
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA "unifit"
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO unifit_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA "unifit"
  GRANT USAGE, SELECT ON SEQUENCES TO unifit_app;

-- A migração 010 ligou o RLS em todas as tabelas, sem política: só o dono (postgres) passava. Este usuário
-- não é dono, então precisa de uma política por tabela. Ela libera tudo SÓ para unifit_app: anon e
-- authenticated (API pública do Supabase) continuam sem acesso nenhum.
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'unifit' LOOP
    EXECUTE format('DROP POLICY IF EXISTS backend_unifit ON "unifit".%I', t.tablename);
    EXECUTE format('CREATE POLICY backend_unifit ON "unifit".%I FOR ALL TO unifit_app USING (true) WITH CHECK (true)',
                   t.tablename);
  END LOOP;
END $$;

-- Conferência: deve listar só SELECT/INSERT/UPDATE/DELETE para unifit_app.
-- SELECT table_name, string_agg(privilege_type, ', ') FROM information_schema.role_table_grants
--  WHERE grantee = 'unifit_app' GROUP BY table_name ORDER BY 1;
