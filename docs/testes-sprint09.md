# Testes e correções (Sprint 09)

Testes funcionais, de validação e de navegação do UniFit 1.1.1, com o registro dos bugs encontrados.
Todos são automatizados e rodam a cada mudança:

```bash
cd backend && python -m pytest          # API + banco (Postgres real, schema temporário)
cd frontend && npm test                 # telas (Vitest + Testing Library)
```

| Suíte | Arquivos | Testes | Resultado (05/12/2026) |
|---|---|---|---|
| Backend | 19 | TOTAL_BACKEND | RESULTADO_BACKEND |
| Frontend | 13 | 90 | 90 passaram |

## 1. Testes funcionais

Conferem se cada funcionalidade faz o que o requisito pede. O resultado é conferido pela consulta (ex.: depois de
dar baixa, a mensalidade aparece como paga para o aluno), não só pelo status da resposta.

### Jornada de ponta a ponta (`backend/tests/test_funcional_jornada.py`)
Um dia de uso da academia, passando pelos módulos na ordem em que as pessoas usam:

| Etapa | Operação | Confere |
|---|---|---|
| 1. Planos | cadastrar, consultar, alterar | o valor novo aparece na lista |
| 2. Alunos | cadastrar (já matriculado), buscar, atualizar | a busca acha 1 aluno; o telefone foi gravado |
| 3. Conta do aluno | criar conta com e-mail e CPF da ficha, login na aba Aluno | a conta é ligada à ficha e vê a matrícula ativa |
| 4. Financeiro | dar baixa na mensalidade | o aluno vê a mensalidade como paga |
| 5. Check-in | entrada e saída pela recepção | o aluno vê o check-in com saída |
| 6. Aulas | cadastrar aula, aluno reserva e **cancela** (exclusão) | a reserva some da agenda do aluno |
| 7. Treinos | instrutor monta a ficha, aluno registra e **apaga** a sessão (exclusão) | a lista de sessões fica vazia |
| 8. Gestão | dashboard e auditoria | a auditoria registrou plano, matrícula e baixa |
| 9. Sair | logout | o token deixa de valer na hora |

### Cobertura por módulo

| Módulo | Cadastro | Consulta | Atualização | Exclusão / inativação | Arquivo de teste |
|---|---|---|---|---|---|
| Autenticação | cadastro de aluno e da equipe | `/auth/me` | troca e recuperação de senha | sair, sair de todos | `test_auth`, `test_recuperacao_senha`, `test_primeiro_acesso`, `test_sessoes_e_2fa` |
| 2FA | configurar e ligar | estado no perfil e na lista de usuários | — | desligar (próprio e pelo admin) | `test_sessoes_e_2fa` |
| Meu perfil | foto | perfil | dados, e-mail, senha | remover foto | `test_perfil` |
| Usuários | criar | listar | aprovar, trocar perfil | desativar | `test_permissoes`, `test_auditoria_e_sessao` |
| Alunos | criar com matrícula | busca, filtros, paginação, CSV | ficha | — (histórico é mantido) | `test_regras`, `test_auditoria_paginacao_exportacao` |
| Planos e matrículas | plano, matrícula | listas paginadas | plano, situação da matrícula | inativar plano, cancelar matrícula | `test_regras`, `test_auditoria_e_sessao` |
| Financeiro | mensalidade (automática) | lista, resumo, histórico, CSV | baixa, reabrir, recusar informe | cancelar mensalidade | `test_regras`, `test_auditoria_e_sessao` |
| Check-in | entrada | do dia, do aluno | saída | — | `test_regras`, `test_qa_acesso` |
| Aulas | aula, reserva | grade, reservas | aula, presença | cancelar reserva | `test_aulas`, `test_qa_acesso` |
| Treinos | exercício, ficha, sessão | fichas, evolução | ficha | apagar sessão | `test_qa_acesso`, `test_regras` |
| Postura | envio do vídeo | análise, calibração | avaliação do instrutor | — | `test_postura_*` |
| Relatórios e auditoria | — | indicadores, trilha com filtros | — | — | `test_auditoria_paginacao_exportacao` |
| API keys | criar | listar | — | revogar | `test_seguranca`, `ChavesApi.test.jsx` |

## 2. Registro de bugs

| Nº | Encontrado em | Problema | Correção | Teste que garante | Situação |
|---|---|---|---|---|---|
| B14 | Sprint 08 | Linhas do gráfico da análise de postura invisíveis: as cores `--s1`…`--s4` não existiam no tema | Cores definidas no `:root` | `estilos.test.js` (toda `var(--x)` usada precisa existir) | Corrigido |
| B15 | Sprint 08 | Botões da paginação empilhados: o estilo de coluna do menu valia para todo `<nav>` | Regra restrita a `aside nav` | `estilos.test.js` | Corrigido |
| B16 | Testes de validação | Erro de formato (e-mail mal escrito, campo faltando, senha curta, número fora da faixa) aparecia só como "Dados inválidos", sem dizer o campo | O backend responde o 422 com `mensagem` em português e o nome do campo (`app/validacao.py`); a tela mostra essa frase | `test_validacoes.py` (35 casos) | Corrigido |
| B17 | Sprint 08 (R7) | "Sair" só apagava o token do navegador; uma cópia valia até vencer (até 7 dias) | Revogação no servidor + "Sair de todos os aparelhos" (migração 015) | `test_sessoes_e_2fa.py`, `App.test.jsx` | Corrigido |
| B18 | Testes do 2FA | Com 2FA, digitar a senha certa zerava o contador de códigos errados: dava para testar códigos sem limite | O contador só zera depois do código certo | `test_codigos_errados_bloqueiam_e_senha_certa_nao_zera_o_contador` | Corrigido antes da entrega |
| B19 | Revisão do "Sair" | O pedido de sair iria sem o token: o axios monta o cabeçalho depois, quando o token já foi apagado | O cabeçalho vai pronto no próprio pedido | revisão de código | Corrigido antes da entrega |
| B20 | Testes do 2FA | Teste do "código já usado" dependia do relógio (falhava na virada dos 30 s) | O teste usa o intervalo gravado no banco | o próprio teste, repetido | Corrigido |

**Observação (não é bug):** `PUT /alunos/{id}` substitui a ficha inteira. Campo que não for enviado fica vazio. A
tela sempre envia a ficha completa; quem integrar pela API deve fazer o mesmo (o teste funcional caiu nisso).

### Pendências e ações previstas

| Pendência | Ação prevista | Responsável |
|---|---|---|
| Senha do banco curta e backend como `postgres` (R4) | Trocar a senha no Supabase e aplicar `banco/016_usuario_backend.sql` (testado) | Dono do projeto Supabase |
| HTTPS no servidor próprio | Seguir `docs/melhorias-sprint08.md` (Caddy + domínio). Para a apresentação, o túnel `cloudflared` já usa HTTPS | Equipe |
| Tags `v1.1.0` e `v1.1.1` no GitHub | Criar depois do commit da 1.1.1 (`git tag v1.1.1 && git push --tags`) | Equipe |

Resolvidas ainda na Sprint 09: QR code na configuração do 2FA (pacote `qrcode`, carregado só nessa tela), recusa
de senhas muito comuns (R6, `app/senhas_comuns.py`) e testes automatizados da IA de evasão e do benchmark
(`test_ia_evasao.py`, 12 testes: dados, treino, acurácia acima de 70%, sentido do risco, rota do relatório,
permissões e benchmark).

## 3. Testes de validação

Dados inválidos são recusados com uma mensagem que diz **o campo e o que corrigir**
(`backend/tests/test_validacoes.py`, 35 testes). Exemplos:

| Situação | Entrada | Mensagem para o usuário |
|---|---|---|
| Campo obrigatório | cadastro sem nome | Nome: campo obrigatório. |
| Formato | e-mail `ana@` | Formato de e-mail inválido. |
| Tamanho mínimo | senha `1234567` | Senha: precisa ter pelo menos 8 caractere(s). |
| Tamanho máximo | senha de 73 caracteres | Senha: pode ter no máximo 72 caracteres. |
| Senha fraca | `12345678`, `Senha123`, `aaaaaaaaa` | Essa senha é muito comum e fácil de adivinhar. Escolha outra. |
| Dígito verificador | CPF `111.111.111-11` | CPF inválido. |
| Faixa numérica | plano com valor -1 / duração 0 | Valor: precisa ser no mínimo 0. / Duração (dias): precisa ser maior que 0. |
| Tipo | valor `"cem"` | Valor: precisa ser um número. |
| Horário | aula das 25:00 | Hora de início: horário inválido. |
| Regra entre campos | aula termina antes de começar | A hora de término deve ser depois da hora de início. |
| Valor impossível | altura 20 cm | Altura (cm): precisa ser no mínimo 50. |
| Data | nascimento no futuro / chave de API vencida | Data de nascimento inválida. / A data de expiração não pode ser no passado. |
| Lista vazia | treino sem exercícios | Exercícios: informe pelo menos 1. |
| Um ou outro | "Esqueci a senha" sem e-mail nem telefone | Informe o e-mail ou o telefone. |
| Corpo quebrado | JSON inválido | O corpo da requisição não é um JSON válido. |
| Regra de negócio | e-mail ou CPF já cadastrado | 409 explicando qual dos dois já está cadastrado |
| Regra de negócio | plano inexistente | 404 com a explicação |
| Segurança | senha errada × e-mail inexistente | a mesma mensagem: não revela quais e-mails existem |

Na tela, os campos também têm validação do navegador (`required`, `minLength`, `type="email"`, só dígitos no
código do 2FA), mas a regra que vale é a do servidor: ele confere tudo de novo.

## 4. Testes de navegação

`frontend/src/App.test.jsx` (34 testes) abre o app em cada endereço, com cada perfil, e confere a tela e o endereço
final. Menus e redirecionamentos:

| Perfil | Itens do menu | Tela de entrada |
|---|---|---|
| Administrador | Dashboard, Alunos, Planos e matrículas, Aulas & Agenda, Financeiro, Check-in, Treinos, Análise de postura, Relatórios, Usuários, Auditoria | Dashboard |
| Recepção | Dashboard, Alunos, Planos e matrículas, Aulas & Agenda, Financeiro, Check-in | Dashboard |
| Instrutor | Dashboard, Alunos, Aulas & Agenda, Treinos, Análise de postura | Dashboard |
| Aluno (plano em dia) | Início, Pagamentos, Aulas & Agenda, Check-in, Treinos | Início |
| Aluno (plano vencido) | Pagamentos | Pagamentos |

| Fluxo | Resultado esperado (testado) |
|---|---|
| Sem login, abrir `/financeiro` | vai para o login, guardando a tela; depois do login volta para ela se o perfil puder |
| Telas públicas (`/cadastro`, `/esqueci-senha`, `/primeiro-acesso`, links do e-mail) | abrem sem login |
| Recepção abre `/usuarios` ou `/postura`; instrutor abre `/financeiro` ou `/auditoria`; aluno abre `/alunos` ou `/relatorios` | volta para a tela de entrada do perfil (sem tela em branco nem erro) |
| Endereço inexistente | tela de entrada do perfil |
| Endereço antigo `/meus-dados` | Início |
| Mesma rota, perfis diferentes (`/check-in`) | aluno vê o próprio check-in; recepção vê o da academia |
| Clique no menu | abre a tela e marca o item como atual |
| Card do usuário | abre Meu perfil (todos os perfis); com plano vencido, o aluno ainda alcança o perfil |
| Botão sair | encerra a sessão e volta ao login |
| Aluno sem nenhum plano | escolhe o plano antes de entrar |
| Aluno devendo a 1ª mensalidade | entra direto em Pagamentos |
| Resumo do plano não carregou | não tranca o aluno fora (a API continua barrando o que não pode) |

O menu só esconde; quem barra de verdade é a API. As permissões de cada rota da API por perfil (403) estão em
`test_permissoes.py`, `test_qa_acesso.py` e `test_seguranca.py`, e o 2FA/admin em `test_sessoes_e_2fa.py`.
