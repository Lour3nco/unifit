-- 015: logout com revogação imediata do token e verificação em duas etapas (2FA por aplicativo autenticador).
-- Só adiciona colunas e uma tabela. Pode rodar mais de uma vez. Rode no SQL Editor do Supabase.

-- "Sair": o identificador (jti) do token fica aqui até a hora em que ele venceria sozinho. A rotina do backend
-- apaga as linhas vencidas, então a tabela fica pequena (só tokens que ainda estariam valendo).
CREATE TABLE IF NOT EXISTS "unifit".sessoes_revogadas (
    jti character varying(32) PRIMARY KEY,
    usuario_id bigint REFERENCES "unifit".usuarios(id) ON DELETE CASCADE,
    expira_em timestamp with time zone NOT NULL
);
CREATE INDEX IF NOT EXISTS sessoes_revogadas_expira_idx ON "unifit".sessoes_revogadas (expira_em);

ALTER TABLE "unifit".usuarios
    -- "Sair de todos os aparelhos": tokens emitidos antes deste momento deixam de valer
    ADD COLUMN IF NOT EXISTS sessoes_validas_desde timestamp with time zone,
    -- 2FA (TOTP, RFC 6238). O segredo é gravado ao iniciar a configuração; só vale depois de ativado
    ADD COLUMN IF NOT EXISTS totp_segredo character varying(64),
    ADD COLUMN IF NOT EXISTS totp_ativo boolean DEFAULT false NOT NULL,
    -- último intervalo de 30 s aceito: o mesmo código não entra duas vezes (contra quem o viu na tela)
    ADD COLUMN IF NOT EXISTS totp_ultimo_passo bigint;

-- mesma proteção da migração 010: nada para os papéis da API pública do Supabase
ALTER TABLE "unifit".sessoes_revogadas ENABLE ROW LEVEL SECURITY;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    EXECUTE 'REVOKE ALL ON "unifit".sessoes_revogadas FROM anon, authenticated';
  END IF;
END $$;
