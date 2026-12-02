-- 010: defesa em profundidade contra vazamento pela Data API do Supabase (docs/seguranca.md, S11).
--
-- O Supabase publica uma API REST (PostgREST) com os papéis "anon" (visitante, chave pública) e
-- "authenticated". Hoje eles não têm acesso ao schema "unifit", mas basta alguém marcar o schema em
-- "Exposed schemas" e dar um GRANT para CPF, telefone e hash de senha ficarem públicos.
-- Esta migração fecha as duas portas:
--   1) RLS ligado em todas as tabelas, sem nenhuma política: para anon/authenticated, toda consulta volta vazia;
--   2) nenhum privilégio para anon/authenticated/PUBLIC, inclusive em tabelas criadas no futuro.
--
-- O backend conecta como "postgres" (dono das tabelas e com BYPASSRLS), então NADA muda para o app.
-- Pode rodar mais de uma vez. Rode no SQL Editor do Supabase.

DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT c.oid::regclass AS tabela FROM pg_class c
           WHERE c.relnamespace = '"unifit"'::regnamespace AND c.relkind IN ('r', 'p')
  LOOP
    EXECUTE 'ALTER TABLE ' || t.tabela::text || ' ENABLE ROW LEVEL SECURITY';  -- regclass já sai com aspas
  END LOOP;
END $$;

REVOKE ALL ON SCHEMA "unifit" FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA "unifit" FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA "unifit" FROM PUBLIC;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    EXECUTE 'REVOKE ALL ON SCHEMA "unifit" FROM anon, authenticated';
    EXECUTE 'REVOKE ALL ON ALL TABLES IN SCHEMA "unifit" FROM anon, authenticated';
    EXECUTE 'REVOKE ALL ON ALL SEQUENCES IN SCHEMA "unifit" FROM anon, authenticated';
    EXECUTE 'REVOKE ALL ON ALL FUNCTIONS IN SCHEMA "unifit" FROM anon, authenticated';
    EXECUTE 'ALTER DEFAULT PRIVILEGES IN SCHEMA "unifit" REVOKE ALL ON TABLES FROM anon, authenticated';
    EXECUTE 'ALTER DEFAULT PRIVILEGES IN SCHEMA "unifit" REVOKE ALL ON SEQUENCES FROM anon, authenticated';
    EXECUTE 'ALTER DEFAULT PRIVILEGES IN SCHEMA "unifit" REVOKE ALL ON FUNCTIONS FROM anon, authenticated';
  END IF;
END $$;

-- Conferência (deve listar todas as tabelas com rls = true):
-- select relname, relrowsecurity as rls from pg_class
--  where relnamespace = '"unifit"'::regnamespace and relkind = 'r' order by 1;
