# Próximos passos da Sprint 06: o que foi feito

Os 8 itens da seção 9.2 do relatório (`docs/unifit-sprint06.tex`).

| # | Item | Situação | Onde |
|---|---|---|---|
| 1 | Corrigir a edição de aulas e a exibição das aulas de domingo, com teste | Feito | `Aulas.jsx`, `src/agenda.js`, `services/aulas.py` |
| 2 | Redirecionamento após escolher o plano, cartões cortados e mês do cabeçalho da grade | Feito | `src/acessoAluno.js`, `App.jsx`, `src/agenda.js` |
| 3 | Levar a busca do Dashboard para a tela Alunos e abrir o formulário pelo atalho | Feito | `Dashboard.jsx`, `Alunos.jsx` |
| 4 | Aluno com plano vencido ou trancado acessa *Pagamentos* | Feito | `src/acessoAluno.js`, `App.jsx`, `MeusPagamentos.jsx` |
| 5 | Implementar ou remover *Manter conectado* | Implementado | `src/sessao.js`, `Login.jsx`, `security.py` |
| 6 | Limite de login persistente e registro de quem reabriu mensalidades | Feito | `limite.py`, `services/auditoria.py`, migração 013 |
| 7 | Dados de aulas no Dashboard e nos Relatórios | Feito | `dashboard.py`, `relatorios.py`, `services/aulas.py` |
| 8 | Commits por funcionalidade, com mensagens descritivas | Feito | histórico do git |

## 1. Edição de aulas e aulas de domingo
- **Causa da edição:** o botão "Editar aula" passava ao formulário só o número da aula. O formulário abria como
  "Nova aula", e salvar criava outra.
- **Correção da edição:** o botão passa a aula inteira, e o formulário é montado por `formularioDaAula`
  (`src/agenda.js`). A grade da API passou a devolver também o `instrutor_id`, para o instrutor vir selecionado.
- **Domingo:** a grade tem 7 colunas (Seg a Dom), na mesma numeração do backend (0 = segunda ... 6 = domingo).
- **Testes:**
  - backend, `tests/test_aulas.py`: aula de domingo na grade, campos para edição, edição sem duplicar,
    arquivamento e reserva no domingo;
  - frontend, `src/agenda.test.js`: formulário de edição e grade de 7 dias.

## 2. Primeira mensalidade, cartões e cabeçalho
- **Redirecionamento:** a tela de entrada do aluno passou a ser decidida por `telaInicial`. Quem ainda deve a
  primeira mensalidade (nunca pagou e não informou o pagamento) vai direto para *Pagamentos*. Vale logo após
  escolher o plano e também nos logins seguintes, até o pagamento ser informado.
  Teste: `src/acessoAluno.test.js`.
- **Cartões cortados:**
  - a escala da grade passou de 1 para 1,4 px por minuto, e uma aula de 1 hora (84 px) mostra horário, nome,
    instrutor e lotação;
  - aulas curtas usam um cartão compacto (horário, lotação e nome), e o resto aparece no `title` e no modal.
- **Cabeçalho:** "Semana 30 nov – 6 dez" quando a semana atravessa o mês (antes "30–5 nov"). Teste:
  `src/agenda.test.js`.

## 3. Atalhos do Dashboard
- **Busca:** Enter abre *Alunos* já filtrada pelo texto, e o campo diz o que é pesquisado (nome, e-mail ou
  matrícula; antes citava planos).
- **Novo aluno:** o botão abre *Alunos* com o formulário de cadastro aberto.
- **Recarregar a página:** o atalho não se repete.

## 4. Pagamentos para quem está sem plano
- **Plano vencido, trancado ou cancelado:** o aluno entra com o menu reduzido a *Pagamentos* e *Meu perfil*. Em
  *Pagamentos* ele vê o histórico e contrata um plano novo. O título explica a situação: venceu, está trancada ou
  foi cancelada.
- **Nunca teve plano:** continua vendo primeiro a tela de escolha de plano, mas *Pagamentos* e *Meu perfil*
  também abrem.
- **Depois de contratar ou informar um pagamento:** o menu é atualizado na hora.
- **Teste:** `src/acessoAluno.test.js`.

## 5. Manter conectado
- **Marcado (padrão):** o backend emite um token de **7 dias** (`JWT_EXPIRE_LEMBRAR_MINUTES`), guardado no
  `localStorage`. A sessão sobrevive a fechar o navegador.
- **Desmarcado:** token de **60 minutos**, guardado no `sessionStorage`. A sessão termina ao fechar o navegador
  (recomendado em computador compartilhado).
- **Troca de senha:** encerra as duas (versão da senha no token, S3 em `seguranca.md`).
- **Testes:** `tests/test_auditoria_e_sessao.py` (duração do token) e `src/sessao.test.js` (onde o token fica).

## 6. Limite persistente e auditoria
- **Limite de tentativas** (login, links de senha, primeiro acesso, troca de e-mail, cadastros):
  - passou da memória do processo para a tabela `limite_eventos`;
  - não zera quando o backend reinicia e vale para vários processos ou servidores;
  - uma trava por chave (advisory lock) impede que pedidos simultâneos passem juntos do limite;
  - a rotina periódica apaga os eventos que saíram da janela de 15 minutos.
- **Auditoria do financeiro:**
  - baixa, reabertura, recusa de pagamento informado e cancelamento ficam na tabela `auditoria`, com quem fez,
    quando e detalhe;
  - o registro entra na mesma transação da ação: ação recusada (409) não deixa registro;
  - o nome é guardado junto, então o registro continua legível se a conta for apagada;
  - na tela *Financeiro*, cada mensalidade tem o link **Histórico**;
  - a API é `GET /pagamentos/{id}/historico` (recepção e administrador).
- **Testes:** `tests/test_auditoria_e_sessao.py`. Um deles recarrega o módulo para simular o reinício do backend
  e confere que o bloqueio continua.

## 7. Aulas no Dashboard e nos Relatórios
- **Dashboard:** indicador **Aulas hoje**, com as aulas da grade no dia, as reservas e a ocupação das vagas.
- **Relatórios:** gráfico de **presenças em aulas por mês** e tabela das **aulas mais procuradas** (reservas,
  presenças e comparecimento). Contam só aulas que já aconteceram, porque reserva futura ainda não teve chance de
  virar presença.
- **Teste:** `tests/test_aulas.py`.

## 8. Commits
As alterações foram separadas em commits por funcionalidade, cada um com mensagem descritiva. Alguns arquivos
reúnem mudanças de mais de uma funcionalidade (`auth.py`, `schemas.py`, `App.jsx`, `styles.css`). Esses entraram
no commit da mudança principal, e a mensagem diz o que mais vai junto.

## Banco
Migração `backend/banco/013_limites_e_auditoria.sql` (tabelas `limite_eventos` e `auditoria`, com RLS), aplicada
no banco real em 30/11/2026.

## Testes do frontend
O frontend agora tem testes com **Vitest**: `npm test` na pasta `frontend`. Eles cobrem as regras puras (grade,
navegação do aluno, sessão); as telas em si não têm teste automático.
