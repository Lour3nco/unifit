"""Sprint 08, item 4: logout com revogação imediata do token e verificação em duas etapas (migração 015)."""
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select

from app import totp
from app.config import JWT_SECRET
from app.models import Usuario
from app.reflexao import tabela
from app.services import sessoes

from conftest import SENHA

# RFC 6238, apêndice B: segredo ASCII "12345678901234567890" (SHA-1)
SEGREDO_RFC = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


def _entrar(cliente, email, **extra):
    return cliente.post("/auth/login", json={"email": email, "senha": SENHA, **extra})


def _cabecalho(resposta):
    return {"Authorization": f"Bearer {resposta.json()['access_token']}"}


# ------------------------------------------------------------------ TOTP

def test_codigo_confere_com_os_vetores_da_rfc_6238():
    assert totp.codigo(SEGREDO_RFC, 59 // 30) == "287082"
    assert totp.codigo(SEGREDO_RFC, 1111111109 // 30) == "081804"
    assert totp.codigo(SEGREDO_RFC, 1234567890 // 30) == "005924"


def test_aceita_o_intervalo_vizinho_e_recusa_o_mais_distante():
    agora = 1111111109
    passo = agora // 30
    for vizinho in (passo - 1, passo, passo + 1):
        assert totp.passo_do_codigo(SEGREDO_RFC, totp.codigo(SEGREDO_RFC, vizinho), None, agora) == vizinho
    assert totp.passo_do_codigo(SEGREDO_RFC, totp.codigo(SEGREDO_RFC, passo + 2), None, agora) is None


def test_o_mesmo_codigo_nao_entra_duas_vezes():
    agora = 1111111109
    codigo = totp.codigo(SEGREDO_RFC, agora // 30)
    assert totp.passo_do_codigo(SEGREDO_RFC, codigo, agora // 30, agora) is None
    assert totp.passo_do_codigo(SEGREDO_RFC, codigo, agora // 30 - 1, agora) == agora // 30


def test_codigo_mal_formado_e_recusado_sem_erro():
    for lixo in ("", "12345", "1234567", "abcdef", "12 34 5x"):
        assert totp.passo_do_codigo(SEGREDO_RFC, lixo, None) is None
    assert totp.passo_do_codigo(SEGREDO_RFC, " 287 082 ", None, 59) == 1  # espaços digitados são ignorados


def test_uri_de_configuracao_tem_o_segredo_e_o_emissor():
    uri = totp.uri_de_configuracao("ABC", "ana@x.com")
    assert uri.startswith("otpauth://totp/UniFit%3Aana%40x.com?")
    assert "secret=ABC" in uri and "issuer=UniFit" in uri


# ------------------------------------------------------------------ sair

def test_sair_derruba_o_token_na_hora(cliente, conta):
    u, _ = conta("administrador")
    cab = _cabecalho(_entrar(cliente, u.email))
    assert cliente.get("/auth/me", headers=cab).status_code == 200
    assert cliente.post("/auth/sair", headers=cab).status_code == 204
    r = cliente.get("/auth/me", headers=cab)
    assert r.status_code == 401 and "encerrada" in r.json()["detail"]


def test_sair_nao_derruba_os_outros_aparelhos(cliente, conta):
    u, _ = conta("recepcao")
    celular, computador = _cabecalho(_entrar(cliente, u.email)), _cabecalho(_entrar(cliente, u.email))
    cliente.post("/auth/sair", headers=celular)
    assert cliente.get("/auth/me", headers=computador).status_code == 200


def test_sair_de_todos_derruba_todas_as_sessoes(cliente, conta):
    u, _ = conta("instrutor")
    celular, computador = _cabecalho(_entrar(cliente, u.email)), _cabecalho(_entrar(cliente, u.email))
    assert cliente.post("/auth/sair-de-todos", headers=celular).status_code == 204
    assert cliente.get("/auth/me", headers=celular).status_code == 401
    assert cliente.get("/auth/me", headers=computador).status_code == 401


def test_login_depois_de_sair_de_todos_funciona(cliente, conta, db):
    u, _ = conta("aluno")
    cliente.post("/auth/sair-de-todos", headers=_cabecalho(_entrar(cliente, u.email)))
    # o "iat" do token é em segundos inteiros: simula o login um segundo depois
    db.get(Usuario, u.id).sessoes_validas_desde = datetime.now(timezone.utc) - timedelta(seconds=2)
    db.commit()
    assert cliente.get("/auth/me", headers=_cabecalho(_entrar(cliente, u.email))).status_code == 200


def test_sair_pede_o_token_e_nao_aceita_api_key(cliente, conta):
    _, cab = conta("administrador")
    chave = cliente.post("/minhas-chaves", json={"nome": "teste"}, headers=cab).json()["chave"]
    assert cliente.post("/auth/sair", headers={"X-API-Key": chave}).status_code == 401


def test_token_antigo_sem_jti_e_recusado(cliente, conta):
    u, _ = conta("administrador")
    agora = datetime.now(timezone.utc)
    antigo = jwt.encode({"sub": str(u.id), "perfil": "administrador", "sv": "x", "iat": agora,
                         "exp": agora + timedelta(hours=1)}, JWT_SECRET, algorithm="HS256")
    assert cliente.get("/auth/me", headers={"Authorization": f"Bearer {antigo}"}).status_code == 401


def test_rotina_apaga_revogacoes_de_tokens_ja_vencidos(cliente, conta, db):
    u, cab = conta("administrador")
    cliente.post("/auth/sair", headers=cab)
    revogadas = tabela("sessoes_revogadas")
    db.execute(revogadas.update().values(expira_em=datetime.now(timezone.utc) - timedelta(seconds=1)))
    db.commit()
    assert sessoes.apagar_vencidas() == 1
    assert db.scalar(select(revogadas.c.jti)) is None


# ------------------------------------------------------------------ 2FA

def _ligar_2fa(cliente, cab) -> str:
    segredo = cliente.post("/perfil/dois-fatores/iniciar", headers=cab).json()["segredo"]
    r = cliente.post("/perfil/dois-fatores/ativar", json={"codigo": totp.codigo(segredo, totp.passo_atual())},
                     headers=cab)
    assert r.status_code == 200, r.text
    return segredo


def _proximo_codigo(segredo):
    """O código do intervalo seguinte (aceito pela tolerância); o atual já foi usado ao ligar."""
    return totp.codigo(segredo, totp.passo_atual() + 1)


def test_iniciar_devolve_segredo_e_qr_mas_ainda_nao_liga(cliente, conta):
    u, cab = conta("administrador")
    r = cliente.post("/perfil/dois-fatores/iniciar", headers=cab).json()
    assert r["uri"].startswith("otpauth://totp/") and len(r["segredo"]) == 32
    assert cliente.get("/perfil", headers=cab).json()["dois_fatores"] is False
    assert "access_token" in _entrar(cliente, u.email).json()  # sem ativar, o login continua igual


def test_ativar_com_codigo_errado_nao_liga(cliente, conta):
    _, cab = conta("administrador")
    cliente.post("/perfil/dois-fatores/iniciar", headers=cab)
    assert cliente.post("/perfil/dois-fatores/ativar", json={"codigo": "000000"}, headers=cab).status_code == 400
    assert cliente.get("/perfil", headers=cab).json()["dois_fatores"] is False


def test_com_2fa_a_senha_sozinha_nao_abre_sessao(cliente, conta):
    u, cab = conta("administrador")
    _ligar_2fa(cliente, cab)
    r = _entrar(cliente, u.email).json()
    assert r["requer_2fa"] is True and "access_token" not in r
    # o desafio não serve como token de sessão
    assert cliente.get("/auth/me", headers={"Authorization": f"Bearer {r['desafio']}"}).status_code == 401


def test_login_completo_com_codigo(cliente, conta):
    u, cab = conta("administrador")
    segredo = _ligar_2fa(cliente, cab)
    desafio = _entrar(cliente, u.email).json()["desafio"]
    r = cliente.post("/auth/login/2fa", json={"desafio": desafio, "codigo": _proximo_codigo(segredo)})
    assert r.status_code == 200, r.text
    assert cliente.get("/auth/me", headers=_cabecalho(r)).json()["id"] == u.id


def test_codigo_ja_usado_ao_ligar_nao_serve_no_login(cliente, conta, db):
    u, cab = conta("administrador")
    segredo = _ligar_2fa(cliente, cab)
    db.refresh(u)
    usado = totp.codigo(segredo, u.totp_ultimo_passo)  # o do banco: não depende do relógio
    desafio = _entrar(cliente, u.email).json()["desafio"]
    r = cliente.post("/auth/login/2fa", json={"desafio": desafio, "codigo": usado})
    assert r.status_code == 400


def test_manter_conectado_passa_pelo_desafio(cliente, conta):
    u, cab = conta("administrador")
    segredo = _ligar_2fa(cliente, cab)
    desafio = _entrar(cliente, u.email, manter_conectado=True).json()["desafio"]
    token = cliente.post("/auth/login/2fa", json={"desafio": desafio, "codigo": _proximo_codigo(segredo)}).json()
    dados = jwt.decode(token["access_token"], options={"verify_signature": False})
    assert dados["exp"] - dados["iat"] > 24 * 3600


def test_codigos_errados_bloqueiam_e_senha_certa_nao_zera_o_contador(cliente, conta):
    u, cab = conta("administrador")
    _ligar_2fa(cliente, cab)
    for _ in range(5):
        desafio = _entrar(cliente, u.email).json()["desafio"]  # a senha certa de novo não pode zerar o contador
        assert cliente.post("/auth/login/2fa", json={"desafio": desafio, "codigo": "000000"}).status_code == 400
    assert _entrar(cliente, u.email).status_code == 429


def test_desafio_vencido_ou_forjado_e_recusado(cliente, conta):
    u, cab = conta("administrador")
    segredo = _ligar_2fa(cliente, cab)
    agora = datetime.now(timezone.utc)
    vencido = jwt.encode({"sub": str(u.id), "sv": "x", "aud": "unifit-2fa", "iat": agora - timedelta(minutes=10),
                          "exp": agora - timedelta(minutes=5)}, JWT_SECRET, algorithm="HS256")
    token_de_sessao = cab["Authorization"].split()[1]  # não tem a audiência do desafio
    for desafio in (vencido, token_de_sessao, "lixo"):
        r = cliente.post("/auth/login/2fa", json={"desafio": desafio, "codigo": _proximo_codigo(segredo)})
        assert r.status_code == 401


def test_desafio_cai_se_a_senha_mudar_no_meio_tempo(cliente, conta, db):
    from app.security import hash_senha
    u, cab = conta("administrador")
    segredo = _ligar_2fa(cliente, cab)
    desafio = _entrar(cliente, u.email).json()["desafio"]
    db.get(Usuario, u.id).senha_hash = hash_senha("outra-senha-123")
    db.commit()
    r = cliente.post("/auth/login/2fa", json={"desafio": desafio, "codigo": _proximo_codigo(segredo)})
    assert r.status_code == 401


def test_desligar_pede_senha_e_codigo(cliente, conta):
    u, cab = conta("recepcao")
    segredo = _ligar_2fa(cliente, cab)
    so_senha = cliente.post("/perfil/dois-fatores/desativar", json={"senha_atual": SENHA, "codigo": "000000"},
                            headers=cab)
    assert so_senha.status_code == 400
    senha_errada = cliente.post("/perfil/dois-fatores/desativar",
                                json={"senha_atual": "errada", "codigo": _proximo_codigo(segredo)}, headers=cab)
    assert senha_errada.status_code == 400
    ok = cliente.post("/perfil/dois-fatores/desativar", json={"senha_atual": SENHA, "codigo": _proximo_codigo(segredo)},
                      headers=cab)
    assert ok.status_code == 200
    assert "access_token" in _entrar(cliente, u.email).json()


def test_admin_desliga_2fa_de_quem_perdeu_o_celular_e_fica_na_auditoria(cliente, conta, db):
    admin, cab_admin = conta("administrador")
    u, cab = conta("instrutor")
    _ligar_2fa(cliente, cab)
    lista = {x["id"]: x for x in cliente.get("/usuarios", headers=cab_admin).json()}
    assert lista[u.id]["dois_fatores"] is True
    r = cliente.delete(f"/usuarios/{u.id}/dois-fatores", headers=cab_admin)
    assert r.status_code == 200 and r.json()["dois_fatores"] is False
    assert "access_token" in _entrar(cliente, u.email).json()
    aud = tabela("auditoria")
    linha = db.execute(select(aud).where(aud.c.acao == "usuario.2fa_desligar")).one()
    assert linha.usuario_id == admin.id and linha.entidade_id == u.id


def test_admin_nao_desliga_o_proprio_2fa_pela_lista(cliente, conta):
    admin, cab = conta("administrador")
    _ligar_2fa(cliente, cab)
    assert cliente.delete(f"/usuarios/{admin.id}/dois-fatores", headers=cab).status_code == 400


def test_so_admin_desliga_2fa_de_outra_pessoa(cliente, conta):
    u, cab = conta("instrutor")
    _ligar_2fa(cliente, cab)
    _, cab_recepcao = conta("recepcao")
    assert cliente.delete(f"/usuarios/{u.id}/dois-fatores", headers=cab_recepcao).status_code == 403


def test_segredo_do_2fa_nao_aparece_no_perfil_nem_na_lista(cliente, conta):
    _, cab = conta("administrador")
    segredo = _ligar_2fa(cliente, cab)
    assert segredo not in cliente.get("/perfil", headers=cab).text
    assert segredo not in cliente.get("/usuarios", headers=cab).text
