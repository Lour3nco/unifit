-- 017: revisão final do banco (Sprint 10). Só acrescenta; pode rodar mais de uma vez.
--
-- 1) Toda chave estrangeira ganha índice. Sem ele, apagar a linha referenciada (um usuário, um treino, um
--    exercício) obriga o banco a ler a tabela inteira para aplicar o CASCADE / SET NULL / RESTRICT, e as
--    consultas por esse campo (sessões de um treino, auditoria de um usuário) também ficam lentas.
CREATE INDEX IF NOT EXISTS auditoria_usuario_id_idx ON "unifit".auditoria (usuario_id);
CREATE INDEX IF NOT EXISTS aulas_instrutor_id_idx ON "unifit".aulas (instrutor_id);
CREATE INDEX IF NOT EXISTS postura_avaliacoes_avaliado_por_idx ON "unifit".postura_avaliacoes (avaliado_por);
CREATE INDEX IF NOT EXISTS sessoes_postura_exercicio_id_idx ON "unifit".sessoes_postura (exercicio_id);
CREATE INDEX IF NOT EXISTS sessoes_revogadas_usuario_id_idx ON "unifit".sessoes_revogadas (usuario_id);
CREATE INDEX IF NOT EXISTS treino_itens_exercicio_id_idx ON "unifit".treino_itens (exercicio_id);
CREATE INDEX IF NOT EXISTS treino_sessao_itens_exercicio_id_idx ON "unifit".treino_sessao_itens (exercicio_id);
CREATE INDEX IF NOT EXISTS treino_sessoes_registrado_por_idx ON "unifit".treino_sessoes (registrado_por);
CREATE INDEX IF NOT EXISTS treino_sessoes_treino_id_idx ON "unifit".treino_sessoes (treino_id);
CREATE INDEX IF NOT EXISTS treinos_instrutor_id_idx ON "unifit".treinos (instrutor_id);

-- 2) Sessão revogada sempre é de alguém (o logout grava o dono do token); vazio aqui seria lixo.
DELETE FROM "unifit".sessoes_revogadas WHERE usuario_id IS NULL;
ALTER TABLE "unifit".sessoes_revogadas ALTER COLUMN usuario_id SET NOT NULL;
