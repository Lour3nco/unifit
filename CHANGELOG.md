# Changelog

## 1.2.0 (dezembro de 2026, Sprint 10: versão final)

### Interface
- Meu perfil: cartões repartidos entre as duas colunas (a da esquerda ficava com um vão vazio).
- Chaves de API só para a equipe: o aluno não vê o cartão, e a API recusa criar, listar ou usar chave de aluno
  (inclusive as criadas antes).

### Banco
- Migração 017: índice em todas as chaves estrangeiras (10 faltavam) e `sessoes_revogadas.usuario_id` obrigatório.
- `schema.sql` regenerado com a estrutura final (23 tabelas, índices e RLS); os testes montam o banco só por ele.
- Exportador do schema corrigido: faltavam as colunas `IDENTITY`, e as referências ao schema saíam sem aspas, o
  que fazia o banco dos testes apontar para as tabelas reais (`test_schema_sql.py` impede a volta).

### Correções
- Gráficos: dica sem o espaço antes dos dois-pontos ("Volume: 720 kg").

### Documentação
- `docs/api.md`: referência de todas as rotas, gerada do código (`gerar_doc_api.py`); um teste avisa se ficar
  desatualizada.
- README reescrito: instalação, configuração, execução, banco, testes e documentação.

## 1.1.1 (dezembro de 2026, Sprint 08)

### Segurança
- **Sair** encerra a sessão no servidor na hora; **Sair de todos os aparelhos** em Meu perfil (migração 015).
  Depois de atualizar, todos precisam entrar de novo uma vez.
- **Verificação em duas etapas** (aplicativo autenticador) para qualquer perfil, recomendada ao administrador.
  O administrador desliga o 2FA de quem perdeu o celular (registrado na auditoria).
- Script do usuário de banco com permissão mínima (`banco/016_usuario_backend.sql`, aplicar manualmente).
- Senhas muito comuns ("12345678", "senha123", um caractere repetido) são recusadas no cadastro e na troca.
- QR code na configuração do 2FA (a chave escrita continua para quem não tem câmera).

### Correções
- B14: linhas do gráfico da análise de postura voltaram a aparecer.
- B15: botões da paginação lado a lado de novo.
- B16: erros de validação dizem o campo e o que corrigir ("Senha: precisa ter pelo menos 8 caractere(s).").

### Testes
- Testes funcionais (jornada de ponta a ponta), de validação e de navegação: `docs/testes-sprint09.md`.
- Testes automatizados da IA de evasão e do benchmark CPU x GPU (`tests/test_ia_evasao.py`), antes conferidos à mão.

## 1.1.0 (dezembro de 2026)

### Novidades
- **Meu perfil** (todos os perfis): foto, dados pessoais, troca de e-mail confirmada pelo novo endereço e troca
  de senha. "Meus dados" do aluno virou **Início**.
- **Primeiro acesso:** o aluno cadastrado pela recepção cria a própria senha por um link no e-mail.
- **Aulas & Agenda:** grade de segunda a domingo, edição de aula corrigida e cartões que não cortam o conteúdo.
- **Dashboard e Relatórios** com dados de aulas (ocupação de hoje, presenças por mês, aulas mais procuradas).
- **Análise de postura:**
  - regras por exercício e diagnóstico por repetição;
  - MediaPipe (3D, muito mais rápido);
  - avaliação do instrutor e calibração das regras com base nela.
- **Exportação:** relatórios gerenciais em PDF e financeiro/alunos em CSV (lista inteira).
- **Auditoria:** mensalidades, matrículas, planos e usuários, com tela de consulta e filtros.
- **Paginação no servidor** em alunos, matrículas, mensalidades e auditoria (fim dos limites fixos).
- **Manter conectado** funciona (7 dias marcado; fecha com o navegador desmarcado).
- O aluno com plano vencido ou trancado alcança *Pagamentos*. Quem deve a primeira mensalidade entra direto
  nela, e há aviso no dia do vencimento.

### Segurança (detalhes em `docs/seguranca.md`)
- IP real do cliente atrás de proxy/túnel, para que o limite de login não possa ser burlado nem travar todos.
- Trocar a senha encerra as sessões antigas e revoga as API keys.
- Limites de tentativa gravados no banco, que sobrevivem a reinícios.
- Cabeçalhos de segurança, CSP e CORS restrito.
- Limite em cadastros públicos.
- CSV protegido contra injeção de fórmula.
- CPF escondido do instrutor.
- RLS em todas as tabelas.
- Dependências sem vulnerabilidades conhecidas (`npm audit` e `pip-audit` zerados).

### Banco
Migrações novas: `009` a `014` (aplicar em ordem no SQL Editor do Supabase).

### Testes
- **Backend:** pytest com novos arquivos de segurança, perfil, primeiro acesso, aulas, auditoria, paginação,
  exportação e postura.
- **Frontend:** Vitest + Testing Library, com testes de regras e de telas.

## 1.0.1 (novembro de 2026)
Versão entregue na Sprint 06.
