# Primeiro acesso (aluno cadastrado pela recepção ou pelo administrador)

## Como funciona
1. A recepção cadastra o aluno em **Alunos → Novo aluno**, com o **e-mail** dele. Isso cria só a ficha, sem conta
   no app.
2. Na tela de login, aba **Aluno**, o aluno clica em **"Primeiro acesso"** e digita esse e-mail.
3. Ele recebe o e-mail "UniFit: crie sua senha de acesso", com um link válido por **24 horas**.
4. No link, cria a senha (mínimo de 8 caracteres) e **já entra logado**. A conta nasce ligada à ficha, com o plano e
   as mensalidades que a recepção lançou.

| Situação do e-mail | O que acontece |
|---|---|
| Ficha sem conta | Recebe o link para criar a senha |
| Já tem conta (ex.: criada pelo administrador com senha provisória) | Recebe um link de **definir senha**, o mesmo fluxo do "Esqueci a senha" (30 minutos) |
| Sem ficha nem conta | Nada é enviado. A resposta na tela é a mesma |
| Duas fichas sem conta com o mesmo e-mail | Nada é enviado (fica no log). A recepção precisa corrigir o cadastro |
| Ficha sem e-mail | O aluno pede para a recepção incluir o e-mail |

## Segurança

| Risco | Proteção | Teste (`tests/test_primeiro_acesso.py`) |
|---|---|---|
| Tomar a conta de um aluno sabendo só o e-mail dele | A senha só é criada pelo link enviado **ao e-mail da ficha**. Criar a senha direto na tela permitiria isso | `test_aluno_da_recepcao_cria_a_senha_e_entra` |
| Descobrir quem é aluno da academia | Mesma resposta e mesmo tempo para e-mail com e sem cadastro (o envio roda depois da resposta) | `test_resposta_igual_para_email_com_e_sem_cadastro` |
| Reaproveitar ou adivinhar o link | Token aleatório de 256 bits, uso único, 24 horas. O banco guarda só o SHA-256. Um pedido novo invalida o anterior | `test_link_e_de_uso_unico`, `test_link_vencido_ou_inventado_nao_cria_conta`, `test_novo_pedido_invalida_o_link_anterior`, `test_token_guardado_so_como_hash` |
| Criar duas contas para a mesma ficha | O link é marcado como usado no mesmo comando que o valida, e o banco tem `UNIQUE (usuario_id)` na ficha | `test_ficha_que_ganhou_conta_no_meio_tempo` |
| Disparar e-mails em massa | 3 pedidos por e-mail e 10 por IP a cada 15 minutos (mesmo limite do "Esqueci a senha") | `test_pedidos_tem_limite` |
| Conta da equipe virar aluno | E-mail que já tem conta só recebe o link de senha da própria conta | `test_conta_da_equipe_nao_vira_aluno_pelo_primeiro_acesso` |

## API
- `POST /auth/primeiro-acesso` `{email}`: sempre 200 com a mesma mensagem (429 acima do limite).
- `POST /auth/criar-senha` `{token, senha}`: 201 com o token de login. 400 para link inválido ou vencido; 409 se a
  ficha já ganhou conta.

## Banco
Migração `backend/banco/012_primeiro_acesso.sql`, já aplicada em 16/11/2026: tabela `primeiro_acesso_tokens`, com
RLS ligado e sem acesso para `anon`/`authenticated`.

**Observação:** o link usa o `FRONTEND_URL` do `.env`. Para o aluno abrir no celular, ele precisa ser o endereço
público do sistema (o túnel ou o domínio de produção), não `localhost`.
