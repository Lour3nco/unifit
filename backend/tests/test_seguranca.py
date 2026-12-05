"""Testes de segurança (pentest automatizado). Cada teste cita a vulnerabilidade de docs/seguranca.md (S1, S2...)
ou o controle que ele comprova (C1, C2...).

Rodar só esta bateria, na pasta backend:  python -m pytest tests/test_seguranca.py
"""
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from fastapi.testclient import TestClient

from app import limite
from app.config import JWT_SECRET
from app.main import app
from app.reflexao import tabela
from app.security import ALGORITHM, criar_token, versao_senha
from app.services import recuperacao
from app.services.chaves import criar_chave
from conftest import SENHA, aluno_id_de, gerar_cpf

# rotas abertas de propósito (login, cadastro, recuperação de senha, planos à venda, saúde e documentação)
PUBLICAS = {"/auth/login", "/auth/login/2fa", "/auth/planos", "/auth/cadastro", "/auth/cadastro-equipe",
            "/auth/esqueci-senha", "/auth/redefinir-senha", "/auth/confirmar-email", "/auth/primeiro-acesso",
            "/auth/criar-senha", "/saude", "/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}
# o que um aluno pode alcançar
DO_ALUNO = ("/meu/", "/auth/", "/perfil")  # /perfil: todos os perfis; chaves de API são só da equipe


def _rotas():
    """(método, caminho com {params} trocados por 1) de todas as rotas da API, lidas do esquema OpenAPI do
    próprio app: uma rota nova entra no teste automaticamente."""
    for caminho, metodos in app.openapi()["paths"].items():
        if caminho not in PUBLICAS:
            for metodo in metodos:
                yield metodo.upper(), re.sub(r"\{[^}]+\}", "1", caminho)


ROTAS = sorted(set(_rotas()))


def _token(payload: dict, segredo: str = JWT_SECRET, alg: str = ALGORITHM) -> dict:
    return {"Authorization": f"Bearer {jwt.encode(payload, segredo, algorithm=alg)}"}


def _payload(u, **extra) -> dict:
    agora = datetime.now(timezone.utc)
    return {"sub": str(u.id), "perfil": "aluno", "sv": versao_senha(u.senha_hash), "jti": "teste", "iat": agora,
            "exp": agora + timedelta(hours=1), **extra}


# ---------------------------------------------------------------- C1: autenticação e autorização em TODAS as rotas

def test_inventario_de_rotas_nao_esta_vazio():
    assert len(ROTAS) > 50  # se o app mudar de estrutura, o teste abaixo não pode passar "de graça"


@pytest.mark.parametrize("metodo,rota", ROTAS)
def test_toda_rota_protegida_recusa_quem_nao_fez_login(cliente, metodo, rota):
    r = cliente.request(metodo, rota)
    assert r.status_code == 401, f"{metodo} {rota} respondeu {r.status_code} sem login"


def test_aluno_nao_alcanca_nenhuma_rota_da_equipe(cliente, conta):
    """Varre todas as rotas fora da área do aluno com um token de aluno: todas precisam dar 403."""
    _, auth = conta("aluno")
    falhas = [f"{m} {rota}: {cliente.request(m, rota, headers=auth).status_code}"
              for m, rota in ROTAS if not rota.startswith(DO_ALUNO)]
    falhas = [f for f in falhas if not f.endswith(": 403")]
    assert not falhas, "rotas da equipe abertas para aluno:\n" + "\n".join(falhas)


def test_equipe_nao_usa_a_area_do_aluno(cliente, conta):
    _, auth = conta("recepcao")
    for m, rota in ROTAS:
        if rota.startswith("/meu/"):
            assert cliente.request(m, rota, headers=auth).status_code == 403, f"{m} {rota}"


# ---------------------------------------------------------------- C2: token JWT forjado ou adulterado

def test_token_com_alg_none_e_recusado(cliente, conta):
    u, _ = conta("administrador")
    falso = jwt.encode(_payload(u, perfil="administrador"), key=None, algorithm="none")
    assert cliente.get("/usuarios", headers={"Authorization": f"Bearer {falso}"}).status_code == 401


def test_token_assinado_com_outro_segredo_e_recusado(cliente, conta):
    u, _ = conta("administrador")
    assert cliente.get("/usuarios", headers=_token(_payload(u), segredo="x" * 64)).status_code == 401


def test_token_vencido_e_recusado(cliente, conta):
    u, _ = conta("administrador")
    vencido = _payload(u, exp=datetime.now(timezone.utc) - timedelta(seconds=1))
    assert cliente.get("/usuarios", headers=_token(vencido)).status_code == 401


def test_payload_adulterado_invalida_a_assinatura(cliente, conta):
    """Trocar o "sub" por outro usuário mantendo a assinatura original não funciona."""
    aluno, auth = conta("aluno")
    admin, _ = conta("administrador")
    cab, corpo, assinatura = auth["Authorization"].split()[1].split(".")
    novo = jwt.utils.base64url_encode(
        f'{{"sub":"{admin.id}","perfil":"administrador","sv":"x","exp":9999999999}}'.encode()).decode()
    r = cliente.get("/usuarios", headers={"Authorization": f"Bearer {cab}.{novo}.{assinatura}"})
    assert r.status_code == 401


def test_perfil_no_token_nao_da_poder(cliente, conta):
    """Token válido de aluno com perfil "administrador" escrito: o perfil vale o do banco."""
    u, _ = conta("aluno")
    assert cliente.get("/usuarios", headers=_token(_payload(u, perfil="administrador"))).status_code == 403


@pytest.mark.parametrize("sub", ["abc", None, "1 or 1=1"])
def test_sub_invalido_da_401_e_nao_500(cliente, sub):
    p = {"sub": sub, "sv": "x", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}
    assert cliente.get("/auth/me", headers=_token(p)).status_code == 401


def test_token_sem_versao_da_senha_formato_antigo_e_recusado(cliente, conta):
    u, _ = conta("administrador")
    antigo = {"sub": str(u.id), "perfil": "administrador", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}
    assert cliente.get("/usuarios", headers=_token(antigo)).status_code == 401


# ---------------------------------------------------------------- S3: troca de senha encerra sessões e API keys

def _redefinir(cliente, db, u, nova="nova-senha-forte-9"):
    link = recuperacao.gerar_link(db, u, "email")
    token = link.split("token=")[1]
    assert cliente.post("/auth/redefinir-senha", json={"token": token, "senha": nova}).status_code == 200


def test_redefinir_senha_derruba_tokens_emitidos_antes(cliente, conta, db):
    u, auth = conta("aluno")
    assert cliente.get("/auth/me", headers=auth).status_code == 200
    _redefinir(cliente, db, u)
    r = cliente.get("/auth/me", headers=auth)
    assert r.status_code == 401 and "senha foi alterada" in r.json()["detail"]
    login = cliente.post("/auth/login", json={"email": u.email, "senha": "nova-senha-forte-9"})
    assert login.status_code == 200
    assert cliente.get("/auth/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"}).status_code == 200


def test_redefinir_senha_revoga_as_api_keys(cliente, conta, db):
    u, auth = conta("recepcao")
    chave = cliente.post("/minhas-chaves", json={"nome": "integração"}, headers=auth).json()["chave"]
    assert cliente.get("/alunos", headers={"X-API-Key": chave}).status_code == 200
    _redefinir(cliente, db, u)
    assert cliente.get("/alunos", headers={"X-API-Key": chave}).status_code == 401


def test_trocar_senha_pelo_script_tambem_derruba_o_token(cliente, conta, db):
    """Qualquer mudança no hash (ex.: redefinir_senha.py) invalida a sessão, não só o fluxo do e-mail."""
    from app.security import hash_senha
    u, auth = conta("administrador")
    u.senha_hash = hash_senha("outra-senha-123")
    db.commit()
    assert cliente.get("/usuarios", headers=auth).status_code == 401


# ---------------------------------------------------------------- S1/S2: IP do cliente e limite de tentativas

def _req(par: str, xff: str | None = None):
    return SimpleNamespace(client=SimpleNamespace(host=par), headers={"x-forwarded-for": xff} if xff else {})


@pytest.mark.parametrize("par,xff,esperado", [
    ("200.1.1.1", None, "200.1.1.1"),                                   # direto, sem proxy
    ("200.1.1.1", "6.6.6.6", "200.1.1.1"),                              # cliente direto não escolhe o próprio IP
    ("::ffff:127.0.0.1", "::ffff:127.0.0.1", "::ffff:127.0.0.1"),       # navegador no próprio PC, via Vite
    ("::ffff:127.0.0.1", "200.1.2.3,::ffff:127.0.0.1", "200.1.2.3"),    # túnel: cloudflared -> Vite -> backend
    ("::1", "6.6.6.6, 200.1.2.3,::1", "200.1.2.3"),                     # túnel com X-Forwarded-For forjado
    ("::ffff:192.168.1.50", None, "::ffff:192.168.1.50"),               # outro aparelho da rede, via Vite
])
def test_ip_do_cliente(par, xff, esperado):
    assert limite.ip_do_cliente(_req(par, xff)) == esperado


def _falhar_login(cliente, n, xff):
    for i in range(n):
        r = cliente.post("/auth/login", json={"email": f"x{i}@teste.com", "senha": "errada"},
                         headers={"X-Forwarded-For": xff(i)} if xff else {})
        assert r.status_code == 401


def test_forjar_x_forwarded_for_nao_escapa_do_limite_por_ip(cliente):
    """S1: antes, em produção, trocar o X-Forwarded-For a cada tentativa zerava o limite por IP."""
    _falhar_login(cliente, limite.MAX_POR_IP, lambda i: f"10.0.0.{i}")
    r = cliente.post("/auth/login", json={"email": "novo@teste.com", "senha": "errada"},
                     headers={"X-Forwarded-For": "10.9.9.9"})
    assert r.status_code == 429


def test_atras_do_tunel_um_atacante_nao_bloqueia_o_login_de_todos(conta):
    """S2: pelo Vite/túnel todo mundo chegava como 127.0.0.1; 20 erros de uma pessoa travavam o login geral."""
    u, _ = conta("recepcao")
    via_proxy = TestClient(app, client=("127.0.0.1", 50000))
    _falhar_login(via_proxy, limite.MAX_POR_IP, lambda i: f"6.6.6.{i}, 200.0.0.1")
    bloqueado = via_proxy.post("/auth/login", json={"email": "y@teste.com", "senha": "errada"},
                               headers={"X-Forwarded-For": "200.0.0.1"})
    assert bloqueado.status_code == 429  # o atacante (200.0.0.1) foi barrado...
    outro = via_proxy.post("/auth/login", json={"email": u.email, "senha": SENHA},
                           headers={"X-Forwarded-For": "200.0.0.2"})
    assert outro.status_code == 200      # ...e quem está em outro IP continua entrando


def test_limite_por_email_vale_mesmo_trocando_de_ip(cliente, conta):
    """C3: força bruta numa conta só, vinda de vários IPs (botnet), também é barrada."""
    u, _ = conta("administrador")
    via_proxy = TestClient(app, client=("127.0.0.1", 50000))
    for i in range(limite.MAX_POR_EMAIL):
        via_proxy.post("/auth/login", json={"email": u.email, "senha": "errada"},
                       headers={"X-Forwarded-For": f"200.0.1.{i}"})
    r = via_proxy.post("/auth/login", json={"email": u.email, "senha": SENHA},
                       headers={"X-Forwarded-For": "200.0.2.1"})
    assert r.status_code == 429


# ---------------------------------------------------------------- S7: cadastro público com limite

def test_cadastro_publico_tem_limite_por_ip(cliente):
    for i in range(limite.MAX_CADASTROS_POR_IP):
        r = cliente.post("/auth/cadastro-equipe", json={"nome": f"Pessoa {i}", "email": f"p{i}@teste.com",
                                                        "senha": SENHA, "perfil": "instrutor"})
        assert r.status_code == 201
    r = cliente.post("/auth/cadastro", json={"nome": "Mais Um", "email": "mais@teste.com", "senha": SENHA,
                                             "cpf": gerar_cpf(777)})
    assert r.status_code == 429


def test_cadastro_publico_nao_cria_administrador(cliente, db):
    r = cliente.post("/auth/cadastro-equipe", json={"nome": "Hacker", "email": "h@teste.com", "senha": SENHA,
                                                    "perfil": "administrador"})
    assert r.status_code == 422
    r = cliente.post("/auth/cadastro", json={"nome": "Hacker", "email": "h2@teste.com", "senha": SENHA,
                                             "cpf": gerar_cpf(778), "perfil": "administrador", "ativo": True})
    assert r.status_code == 201 and r.json()["usuario"]["perfil"] == "aluno"  # campos extras são ignorados


def test_pedido_de_acesso_da_equipe_nao_entra_antes_da_aprovacao(cliente):
    cliente.post("/auth/cadastro-equipe", json={"nome": "Nova", "email": "nova@teste.com", "senha": SENHA,
                                                "perfil": "recepcao"})
    assert cliente.post("/auth/login", json={"email": "nova@teste.com", "senha": SENHA}).status_code == 403


# ---------------------------------------------------------------- C4: injeção de SQL

INJECOES = ["' OR '1'='1", "'; DROP TABLE alunos; --", "%' UNION SELECT senha_hash FROM usuarios --", "\\",
            "' OR 1=1; --", "\"; SELECT pg_sleep(5); --"]


@pytest.mark.parametrize("rota", ["/alunos", "/pagamentos", "/matriculas"])
def test_busca_nao_e_vulneravel_a_sql_injection(cliente, conta, db, plano_id, rota):
    from app.services.academia import criar_matricula
    aluno, _ = conta("aluno")  # há dados no banco: uma injeção que funcionasse devolveria esta linha
    criar_matricula(db, aluno_id_de(db, aluno), plano_id)
    _, auth = conta("administrador")
    assert aluno.nome in cliente.get(rota, headers=auth).text  # sem busca, a linha aparece
    for carga in INJECOES:
        r = cliente.get(rota, params={"busca": carga}, headers=auth)
        assert r.status_code == 200, f"{rota} {carga!r}: {r.status_code} {r.text[:200]}"
        assert aluno.nome not in r.text, f"{rota} {carga!r} devolveu dados"
    assert aluno.nome in cliente.get(rota, headers=auth).text  # e a tabela continua lá


def test_login_com_sql_injection_no_email_nao_entra(cliente, conta):
    conta("administrador")
    r = cliente.post("/auth/login", json={"email": "' OR 1=1 --@teste.com", "senha": "' OR '1'='1"})
    assert r.status_code in (401, 422)


# ---------------------------------------------------------------- C5: acesso a dados de outra pessoa (IDOR)

def test_ninguem_revoga_api_key_de_outra_pessoa(cliente, conta):
    _, auth_a = conta("instrutor")
    _, auth_b = conta("recepcao")
    chave = cliente.post("/minhas-chaves", json={"nome": "da recepção"}, headers=auth_b).json()
    assert cliente.delete(f"/minhas-chaves/{chave['id']}", headers=auth_a).status_code == 404
    assert cliente.get("/alunos", headers={"X-API-Key": chave["chave"]}).status_code == 200
    assert cliente.get("/minhas-chaves", headers=auth_a).json() == []  # e nem vê a chave na lista


def test_aluno_nao_tem_chave_de_api(cliente, conta):
    _, auth = conta("aluno")
    assert cliente.get("/minhas-chaves", headers=auth).status_code == 403
    assert cliente.post("/minhas-chaves", json={"nome": "minha"}, headers=auth).status_code == 403


def test_chave_antiga_de_aluno_para_de_funcionar(cliente, conta, db):
    """Chaves criadas antes da Sprint 10, quando o aluno ainda podia, não entram mais."""
    u, _ = conta("aluno")
    chave = criar_chave(db, u.id, "antiga", None)["chave"]
    assert cliente.get("/meu/resumo", headers={"X-API-Key": chave}).status_code == 401


def test_aluno_nao_informa_pagamento_de_outro(cliente, conta, db, plano_id):
    from app.services.academia import criar_matricula
    a, auth_a = conta("aluno")
    b, _ = conta("aluno")
    criar_matricula(db, aluno_id_de(db, b), plano_id)
    pag, mat = tabela("pagamentos"), tabela("matriculas")
    pid = db.execute(pag.select().join(mat, mat.c.id == pag.c.matricula_id)
                     .where(mat.c.aluno_id == aluno_id_de(db, b))).first().id
    r = cliente.post(f"/meu/pagamentos/{pid}/informar", json={"forma": "pix"}, headers=auth_a)
    assert r.status_code == 404


def test_aluno_nao_apaga_sessao_de_treino_de_outro(cliente, conta, db):
    _, auth_a = conta("aluno")
    b, _ = conta("aluno")
    tr, ses = tabela("treinos"), tabela("treino_sessoes")
    aluno_b = aluno_id_de(db, b)
    treino = db.execute(tr.insert().values(aluno_id=aluno_b, nome="Ficha A").returning(tr.c.id)).scalar_one()
    sessao = db.execute(ses.insert().values(treino_id=treino, aluno_id=aluno_b).returning(ses.c.id)).scalar_one()
    db.commit()
    assert cliente.delete(f"/meu/sessoes/{sessao}", headers=auth_a).status_code == 404
    assert db.execute(ses.select().where(ses.c.id == sessao)).first() is not None


def test_aluno_nao_troca_o_dono_da_propria_ficha(cliente, conta, db):
    """Mass assignment: campos que não estão no formulário (usuario_id, id, email) são ignorados."""
    a, auth = conta("aluno")
    b, _ = conta("aluno")
    r = cliente.put("/meu/dados", json={"telefone": "11999998888", "usuario_id": b.id, "id": 999,
                                        "email": "outro@teste.com"}, headers=auth)
    assert r.status_code == 200
    alu = tabela("alunos")
    ficha = db.execute(alu.select().where(alu.c.id == aluno_id_de(db, a))).first()
    assert ficha.usuario_id == a.id and ficha.email == a.email


# ---------------------------------------------------------------- C6: dados sensíveis nunca saem na resposta

def test_hash_de_senha_e_api_key_nao_aparecem_nas_respostas(cliente, conta, db):
    _, auth = conta("administrador")
    criada = cliente.post("/minhas-chaves", json={"nome": "teste"}, headers=auth).json()
    for rota in ("/usuarios", "/auth/me", "/minhas-chaves", "/alunos"):
        corpo = cliente.get(rota, headers=auth).text
        assert "senha" not in corpo and "$2b$" not in corpo and "token_hash" not in corpo, rota
        assert criada["chave"] not in corpo, rota
    ak = tabela("api_keys")
    guardado = db.execute(ak.select().where(ak.c.id == criada["id"])).first()
    assert guardado.token_hash != criada["chave"] and len(guardado.token_hash) == 64  # só o SHA-256


# ---------------------------------------------------------------- S5: cabeçalhos e CORS

def test_respostas_da_api_tem_cabeçalhos_de_seguranca(cliente, conta):
    _, auth = conta("administrador")
    for r in (cliente.get("/usuarios", headers=auth), cliente.get("/auth/me"), cliente.get("/saude")):
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["X-Frame-Options"] == "DENY"
        assert r.headers["Cache-Control"] == "no-store"
        assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]


def test_cors_nao_libera_site_desconhecido(cliente):
    r = cliente.get("/auth/planos", headers={"Origin": "https://site-malicioso.example"})
    assert "access-control-allow-origin" not in r.headers
    pre = cliente.options("/auth/login", headers={"Origin": "https://site-malicioso.example",
                                                  "Access-Control-Request-Method": "POST"})
    assert pre.headers.get("access-control-allow-origin") is None


# ---------------------------------------------------------------- C7: upload (análise de postura)

def test_upload_recusa_arquivo_que_nao_e_video(cliente, conta, db):
    _, auth = conta("instrutor")
    aluno, _ = conta("aluno")
    ex = tabela("exercicios")
    ex_id = db.execute(ex.insert().values(nome="Agachamento").returning(ex.c.id)).scalar_one()
    db.commit()
    for nome in ("virus.exe", "pagina.html", "video.mp4.php", "sem_extensao"):
        r = cliente.post("/postura", data={"aluno_id": aluno_id_de(db, aluno), "exercicio_id": ex_id},
                         files={"video": (nome, b"MZ\x90\x00", "application/octet-stream")}, headers=auth)
        assert r.status_code == 422, nome


def test_criar_token_exige_a_senha_do_usuario():
    """Garantia de projeto: não há como emitir token sem amarrá-lo à senha atual."""
    with pytest.raises(TypeError):
        criar_token(1, "aluno")  # type: ignore[call-arg]


# ---------------------------------------------------------------- S10: minimização de dados pessoais (LGPD)

def test_instrutor_nao_ve_nem_busca_cpf(cliente, conta, db):
    aluno, _ = conta("aluno")
    cpf = db.execute(tabela("alunos").select().where(tabela("alunos").c.usuario_id == aluno.id)).first().cpf
    _, instrutor = conta("instrutor")
    _, recepcao = conta("recepcao")
    lista = cliente.get("/alunos", headers=instrutor).json()["itens"]
    assert lista and all(a["cpf"] is None for a in lista)
    assert cliente.get("/alunos", params={"busca": cpf[:6]}, headers=instrutor).json()["itens"] == []
    assert any(a["cpf"] == cpf for a in cliente.get("/alunos", headers=recepcao).json()["itens"])  # a recepção vê
    assert cliente.get("/alunos", params={"busca": cpf[:6]}, headers=recepcao).json()["itens"]
    csv_instrutor = cliente.get("/alunos/exportar.csv", headers=instrutor).text
    assert cpf not in csv_instrutor  # nem pela exportação


# ---------------------------------------------------------------- S11: banco de dados (Data API do Supabase)

def _papel_existe(db, papel):
    from sqlalchemy import text
    return db.execute(text("select 1 from pg_roles where rolname = :p"), {"p": papel}).first() is not None


def test_rls_ligado_em_todas_as_tabelas(db):
    from sqlalchemy import text
    from conftest import SCHEMA
    sem_rls = db.execute(text("select relname from pg_class where relnamespace = cast(:s as regnamespace) "
                              "and relkind = 'r' and not relrowsecurity"), {"s": f'"{SCHEMA}"'}).scalars().all()
    assert sem_rls == []


@pytest.mark.parametrize("papel", ["anon", "authenticated"])
@pytest.mark.parametrize("tabela_alvo", ["usuarios", "alunos", "pagamentos", "api_keys", "senha_tokens"])
def test_papeis_da_api_publica_do_supabase_nao_leem_nada(conta, db, papel, tabela_alvo):
    """Simula quem usa a chave pública (anon) do Supabase: não lê nem altera nada no schema do UniFit."""
    from sqlalchemy import text
    from sqlalchemy.exc import ProgrammingError
    from conftest import SCHEMA
    from app.database import engine
    if not _papel_existe(db, papel):
        pytest.skip("banco de teste não é Supabase")
    conta("aluno")
    with engine.connect() as c, c.begin() as t:
        c.execute(text(f"set local role {papel}"))
        with pytest.raises(ProgrammingError, match="permission denied"):
            c.execute(text(f'select * from "{SCHEMA}"."{tabela_alvo}"'))
        t.rollback()
