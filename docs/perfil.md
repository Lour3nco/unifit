# Meu perfil e Início

## O que mudou para o usuário
- **Menu do aluno:** "Meus dados" virou **Início**, com plano, próxima cobrança, pagamentos e check-ins.
  O endereço antigo `/meus-dados` redireciona para `/inicio`.
- **Meu perfil** (todos os perfis: aluno, recepção, instrutor e administrador): abre clicando no card do usuário
  no rodapé do menu. O botão de sair continua ao lado. A tela tem:

| Seção | O que faz |
|---|---|
| Foto | Adicionar, trocar ou remover. Aparece também no card do menu |
| Dados pessoais | Nome (todos). Para aluno também nascimento, sexo, telefone, altura e peso (com IMC). O CPF só pode ser preenchido se estiver vazio; para corrigir, procure a recepção |
| E-mail de acesso | Troca com a senha atual e confirmação pelo link enviado ao **novo** e-mail |
| Senha | Troca com a senha atual. Este aparelho continua logado; os outros saem |
| Sessão | Sair da conta |
| Chaves de API (só equipe; o aluno não vê o cartão e a API recusa) | Criar (nome e, se quiser, data de expiração), ver a lista (começo da chave, criada em, último uso, expira em, situação) e revogar. A chave completa aparece **uma única vez**, com botão de copiar. É usada no cabeçalho `X-API-Key` por outros sistemas (SoapUI, Postman, scripts) e tem as permissões da conta |

## API

| Rota | Quem | O que faz |
|---|---|---|
| `GET /perfil` | qualquer usuário logado | Dados do perfil, `foto_versao` e `email_pendente` |
| `PUT /perfil` | idem | Salva o nome; para aluno, também os dados da ficha |
| `GET /perfil/foto` | idem | A própria foto (`image/webp`), ou 404 |
| `PUT /perfil/foto` | idem | Envia a foto (multipart, campo `foto`) |
| `DELETE /perfil/foto` | idem | Remove a foto |
| `POST /perfil/senha` | idem | `{senha_atual, nova_senha}`; devolve `access_token` novo |
| `POST /perfil/email` | idem | `{novo_email, senha_atual}`; envia o link de confirmação |
| `POST /auth/confirmar-email` | público | `{token}` do link; aplica a troca |

`/auth/login` e `/auth/me` passaram a devolver `foto_versao`: a data da última troca de foto, ou `null` sem foto.

## Segurança

| Risco | Proteção | Teste (`tests/test_perfil.py`) |
|---|---|---|
| Arquivo malicioso disfarçado de foto (script, SVG, PHP) | O tipo é conferido pelo **conteúdo** (Pillow), não pela extensão: só JPEG, PNG e WebP | `test_foto_recusa_arquivo_que_nao_e_imagem_aceita` |
| Foto enorme ou bomba de descompressão | Até 2 MB e até 40 milhões de pixels | `test_foto_maior_que_2mb_e_recusada`, `test_bomba_de_descompressao_e_recusada` |
| Vazamento de localização pela foto (EXIF/GPS) | O servidor recorta e **regrava** a imagem (WebP 256×256); nada do original é copiado | `test_foto_sai_sem_metadados_gps` |
| Foto acessível a outras pessoas | Só pela própria conta, com login. Fica no banco, não numa pasta pública | `test_toda_rota_protegida_recusa_quem_nao_fez_login` |
| Roubo de conta trocando o e-mail (celular desbloqueado) | Exige a senha atual. A troca só vale com o clique no link do **novo** e-mail (1 hora, uso único, só o hash é guardado) e o e-mail antigo é avisado | `test_troca_de_email_*`, `test_link_*`, `test_token_de_troca_guardado_so_como_hash` |
| Confirmar sem querer (antivírus do provedor de e-mail abre links) | A página do link só confirma no clique do botão | — (frontend) |
| Chutar a senha atual pela tela de perfil | Mesmo limite do login (5 erros por conta em 15 minutos) | `test_chutar_a_senha_atual_tem_o_mesmo_limite_do_login` |
| Sessão roubada continua depois da troca de senha | O token antigo e os dos outros aparelhos caem (S3); o dono recebe e-mail de aviso | `test_troca_senha_mantem_este_aparelho_e_derruba_os_outros` |
| Trocar o CPF para tomar a ficha de outra pessoa | CPF preenchido não muda pelo app (nem pela rota antiga `/meu/dados`) | `test_cpf_ja_preenchido_nao_muda_pelo_app` |
| E-mail ocupado entre o pedido e o clique | A confirmação recusa com 409 | `test_email_ocupado_no_meio_tempo_nao_e_tomado` |

## Banco
Migração `backend/banco/011_perfil.sql`, já aplicada em 16/11/2026:
- colunas `usuarios.foto` (bytea) e `usuarios.foto_atualizada_em`;
- tabela `email_trocas`, com RLS ligado e sem acesso para `anon`/`authenticated`.

A foto ocupa uns 10 a 30 KB por usuário. A coluna é `deferred` no modelo: só é lida quando a própria foto é pedida,
não a cada requisição.

**Implantação:** `pip install -r requirements.txt` (agora inclui `pillow`) e reiniciar o backend.
