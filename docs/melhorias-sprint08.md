# Melhorias da Sprint 08

Itens abertos no documento da Sprint 08 e o que foi feito em cada um.

| Item | Situação | Onde |
|---|---|---|
| B14: linhas do gráfico de postura invisíveis | Corrigido | `frontend/src/styles.css` (`--s1` a `--s4`) |
| B15: botões da paginação empilhados | Corrigido | `frontend/src/styles.css` (`aside nav`) |
| Logout com revogação imediata do token (R7) | Feito | migração 015, `services/sessoes.py` |
| 2FA para administradores (R6) | Feito (opcional, recomendado ao admin) | migração 015, `totp.py`, `services/dois_fatores.py` |
| Usuário do banco sem superpoderes (R4) | Script pronto, **falta aplicar** | `banco/016_usuario_backend.sql` |
| Build de produção com HTTPS | Documentado (abaixo) | `docker-compose.yml`, `frontend/nginx.conf` |
| Trocar a senha do banco (R4) | **Falta fazer** (só o dono do projeto Supabase) | passo 1 abaixo |

## B14 e B15 (CSS)
- **B14:** o gráfico usava `var(--s1)`…`var(--s4)`, que não existiam no tema. As cores foram definidas no `:root`.
- **B15:** a regra `nav{flex-direction:column}` era do menu lateral, mas valia para qualquer `<nav>`, inclusive a
  paginação. Agora é `aside nav{...}`.
- Teste novo `frontend/src/estilos.test.js`: toda `var(--x)` usada nas telas precisa existir no tema e não pode
  haver `nav{` solto. Ele falha com o CSS antigo (conferido).

## Logout com revogação imediata
Antes, "Sair" só apagava o token do navegador; uma cópia (roubada ou esquecida num computador) valia até vencer
(60 minutos, ou 7 dias com "Manter conectado").

- Todo token tem um identificador (`jti`). `POST /auth/sair` grava esse `jti` em `sessoes_revogadas` até a hora em
  que o token venceria; a partir daí ele recebe 401 "Sessão encerrada".
- `POST /auth/sair-de-todos` (botão em **Meu perfil → Sessão**) grava `usuarios.sessoes_validas_desde`: todo
  token emitido antes cai, em todos os aparelhos. As API keys continuam (têm tela própria para revogar).
- A rotina periódica apaga as revogações de tokens que já venceram, então a tabela não cresce.
- Tokens emitidos antes desta versão (sem `jti`) são recusados: **todos precisam entrar de novo uma vez** depois
  da atualização.

## Verificação em duas etapas (2FA)
Código de 6 dígitos de um aplicativo autenticador (Google Authenticator, Microsoft Authenticator, Authy), padrão
TOTP (RFC 6238), implementado só com a biblioteca padrão do Python (`app/totp.py`, testado com os vetores da RFC).

**Para o usuário:** Meu perfil → Verificação em duas etapas → Configurar. Digite a chave mostrada no aplicativo
(no celular, o link abre direto nele) e confirme com o primeiro código. Depois disso, o login pede o código após
a senha. Para desligar: senha atual + um código. Recomendado para administradores; não é obrigatório, para
ninguém ficar trancado fora antes de configurar.

**Perdeu o celular:** o administrador clica em **Desligar 2FA** na tela de Usuários (fica na auditoria como
"Desligou a verificação em duas etapas"). O 2FA de um administrador só outro administrador desliga.

| Proteção | Como |
|---|---|
| A senha sozinha não abre sessão | O login devolve um *desafio* (vale 5 min, audiência própria) que não é aceito como token |
| Chutar códigos | Código errado conta no limite do login (5 por conta em 15 min). A senha certa não zera esse contador |
| Reaproveitar um código visto | O mesmo intervalo de 30 s não é aceito duas vezes |
| Relógio do celular um pouco fora | Aceita o código anterior e o seguinte |
| Senha trocada / conta desativada no meio do login | O desafio deixa de valer |
| Ligar com QR lido errado | Só liga depois de um código certo |

O segredo do 2FA fica no banco em texto (como em quase todos os sistemas que usam TOTP); quem lê o banco também
precisaria da senha, que fica só como hash bcrypt. Ele nunca aparece nas respostas da API depois da configuração.

**Testes:** `backend/tests/test_sessoes_e_2fa.py` (26) e `frontend/src/pages/Login.test.jsx` (etapa do código).

**Falta (opcional):** QR code na tela. A instalação do pacote `qrcode` (MIT) não foi feita; com ele instalado
(`npm install qrcode`), basta desenhar `uri` num `<canvas>`. Hoje a tela mostra a chave e o link `otpauth://`.

## Usuário do banco só para o backend (R4) — aplicar
Hoje o backend entra como `postgres`, dono de tudo. O script `backend/banco/016_usuario_backend.sql` cria o
`unifit_app`, que só lê e altera **linhas** do schema `unifit`. Foi testado numa transação desfeita no fim:

| Tentativa como `unifit_app` | Resultado |
|---|---|
| Ler `usuarios`, `pagamentos` | Permitido |
| `DROP TABLE`, `ALTER TABLE` | "must be owner" |
| `TRUNCATE`, `CREATE TABLE` | "permission denied" |
| Ler o schema `auth` (outro projeto) | "permission denied" |

Passo a passo:
1. **Troque a senha do `postgres`** no Supabase (Project Settings → Database → Reset database password). A atual
   é curta e previsível.
2. No script, troque `TROQUE_ESTA_SENHA` por uma senha forte
   (`python -c "import secrets;print(secrets.token_urlsafe(32))"`) e rode-o no SQL Editor.
3. No `.env` do backend: `DB_USER=unifit_app` (pelo *pooler* do Supabase o usuário fica
   `unifit_app.<id-do-projeto>`, o mesmo sufixo que aparece hoje depois de `postgres.`) e `DB_PASSWORD=` a nova.
4. Reinicie o backend e faça login. Conferência no SQL Editor: a consulta no fim do script.
5. Migrações novas continuam sendo rodadas como `postgres` (no SQL Editor); as tabelas novas já nascem com
   permissão para o `unifit_app`, **mas sem política de RLS**: depois de cada migração que cria tabela, rode de
   novo o bloco `DO $$ ... CREATE POLICY ...` do script.
6. Os testes automáticos continuam usando o `postgres` (precisam criar e apagar schemas): defina
   `TEST_DB_USER`/`TEST_DB_PASSWORD`.

## HTTPS em produção
Sem HTTPS, a senha e o token passam abertos na rede (Wi-Fi da academia, por exemplo).

- **Apresentação/demonstração:** o túnel do `cloudflared` já entrega `https://...trycloudflare.com` com certificado
  válido. É o caminho mais simples para mostrar fora da rede local.
- **Servidor próprio com domínio:** coloque um proxy com certificado automático (Let's Encrypt) na frente do
  `frontend` do `docker-compose.yml`. Exemplo com Caddy:

```yaml
# docker-compose.yml: acrescente o serviço e troque "ports" do frontend por "expose: ["80"]"
  caddy:
    image: caddy:2
    ports: ["80:80", "443:443"]
    command: caddy reverse-proxy --from unifit.seudominio.com.br --to frontend:80
    volumes: [caddy_dados:/data]   # guarda os certificados
volumes:
  caddy_dados:
```

  Com o Caddy na frente, o nginx passa a receber as conexões do Caddy, então ele precisa ler o IP real que o Caddy
  envia (senão o limite de login contaria todo mundo como um IP só). Em `frontend/nginx.conf`, dentro de `server`:

```nginx
set_real_ip_from 172.16.0.0/12;      # rede interna do Docker (só o Caddy fala com o nginx)
real_ip_header X-Forwarded-For;
```

  e, depois de confirmar que o site abre por HTTPS, ligue o HSTS no `frontend/nginx/seguranca.conf`:
  `add_header Strict-Transport-Security "max-age=31536000" always;`

Não foi possível testar com Docker nesta máquina; os trechos seguem a documentação do Caddy e do nginx.
