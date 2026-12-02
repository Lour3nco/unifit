"""Próximos passos 5 e 6 da Sprint 06: "Manter conectado", limite de tentativas persistente no banco e
registro de quem mexeu nas mensalidades (auditoria)."""
import importlib
from datetime import datetime, timezone

import jwt
import pytest

from app import limite
from app.config import JWT_EXPIRE_LEMBRAR_MINUTES, JWT_EXPIRE_MINUTES, JWT_SECRET
from app.reflexao import tabela
from app.services.academia import criar_matricula
from conftest import SENHA, aluno_id_de


def _minutos_de_validade(token: str) -> float:
    dados = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    return (dados["exp"] - dados["iat"]) / 60


# ---------------------------------------------------------------- manter conectado

@pytest.mark.parametrize("manter,minutos", [(True, JWT_EXPIRE_LEMBRAR_MINUTES), (False, JWT_EXPIRE_MINUTES)])
def test_manter_conectado_define_a_duracao_da_sessao(cliente, conta, manter, minutos):
    u, _ = conta("recepcao")
    r = cliente.post("/auth/login", json={"email": u.email, "senha": SENHA, "manter_conectado": manter})
    assert r.status_code == 200
    assert _minutos_de_validade(r.json()["access_token"]) == pytest.approx(minutos, abs=0.1)


def test_sem_a_opcao_a_sessao_e_a_curta(cliente, conta):
    u, _ = conta("aluno")
    token = cliente.post("/auth/login", json={"email": u.email, "senha": SENHA}).json()["access_token"]
    assert _minutos_de_validade(token) == pytest.approx(JWT_EXPIRE_MINUTES, abs=0.1)


def test_sessao_longa_tambem_cai_quando_a_senha_muda(cliente, conta, db):
    from app.security import hash_senha
    u, _ = conta("instrutor")
    token = cliente.post("/auth/login", json={"email": u.email, "senha": SENHA, "manter_conectado": True}).json()["access_token"]
    u.senha_hash = hash_senha("outra-senha-123")
    db.commit()
    assert cliente.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


# ---------------------------------------------------------------- limite de tentativas no banco

def test_falhas_de_login_ficam_gravadas_no_banco(cliente, db):
    cliente.post("/auth/login", json={"email": "alvo@teste.com", "senha": "errada"})
    chaves = {l.chave for l in db.execute(tabela("limite_eventos").select()).all()}
    assert "login:email:alvo@teste.com" in chaves and any(c.startswith("login:ip:") for c in chaves)


def test_bloqueio_continua_depois_de_reiniciar_o_backend(cliente, conta):
    """Antes o contador ficava na memória: reiniciar o processo liberava quem estava sendo bloqueado."""
    u, _ = conta("administrador")
    for _ in range(limite.MAX_POR_EMAIL):
        cliente.post("/auth/login", json={"email": u.email, "senha": "errada"})
    importlib.reload(limite)  # simula o processo novo: nenhum estado em memória sobrevive
    r = cliente.post("/auth/login", json={"email": u.email, "senha": SENHA})
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0


def test_login_certo_zera_as_falhas_do_email(cliente, conta, db):
    u, _ = conta("recepcao")
    cliente.post("/auth/login", json={"email": u.email, "senha": "errada"})
    assert cliente.post("/auth/login", json={"email": u.email, "senha": SENHA}).status_code == 200
    chaves = {l.chave for l in db.execute(tabela("limite_eventos").select()).all()}
    assert f"login:email:{u.email}" not in chaves


def test_rotina_apaga_os_eventos_fora_da_janela(db):
    eventos = tabela("limite_eventos")
    antigo = datetime(2020, 1, 1, tzinfo=timezone.utc)
    db.execute(eventos.insert().values(chave="login:ip:1.1.1.1", criado_em=antigo))
    db.execute(eventos.insert().values(chave="login:ip:2.2.2.2"))
    db.commit()
    assert limite.apagar_vencidos() == 1
    assert [l.chave for l in db.execute(eventos.select()).all()] == ["login:ip:2.2.2.2"]


# ---------------------------------------------------------------- auditoria do financeiro

@pytest.fixture
def pagamento_id(conta, db, plano_id):
    u, _ = conta("aluno")
    criar_matricula(db, aluno_id_de(db, u), plano_id)
    return db.execute(tabela("pagamentos").select()).first().id


def _historico(cliente, auth, pid):
    return cliente.get(f"/pagamentos/{pid}/historico", headers=auth).json()


def test_baixa_e_reabertura_registram_quem_fez(cliente, conta, pagamento_id):
    recepcionista, auth_recepcao = conta("recepcao")
    admin, auth_admin = conta("administrador")
    assert cliente.post(f"/pagamentos/{pagamento_id}/baixa", json={"forma": "pix"}, headers=auth_recepcao).status_code == 200
    assert cliente.post(f"/pagamentos/{pagamento_id}/reabrir", headers=auth_admin).status_code == 200
    historico = _historico(cliente, auth_admin, pagamento_id)
    assert [(h["acao"], h["usuario"]) for h in historico] == [
        ("pagamento.reabrir", admin.nome), ("pagamento.baixa", recepcionista.nome)]  # mais recente primeiro
    assert historico[1]["detalhe"] == "Forma: Pix" and historico[0]["em"]


def test_cancelar_tambem_fica_registrado(cliente, conta, pagamento_id):
    _, auth = conta("recepcao")
    assert cliente.post(f"/pagamentos/{pagamento_id}/cancelar", headers=auth).status_code == 200
    assert [h["acao"] for h in _historico(cliente, auth, pagamento_id)] == ["pagamento.cancelar"]


def test_acao_recusada_nao_fica_registrada(cliente, conta, pagamento_id):
    """Reabrir uma mensalidade que já está em aberto dá 409: nada vai para a auditoria."""
    _, auth = conta("administrador")
    assert cliente.post(f"/pagamentos/{pagamento_id}/reabrir", headers=auth).status_code == 409
    assert _historico(cliente, auth, pagamento_id) == []


def test_registro_sobrevive_a_conta_apagada(cliente, conta, db, pagamento_id):
    recepcionista, auth = conta("recepcao")
    cliente.post(f"/pagamentos/{pagamento_id}/baixa", json={"forma": "dinheiro"}, headers=auth)
    nome = recepcionista.nome
    db.delete(recepcionista)
    db.commit()
    _, auth_admin = conta("administrador")
    assert _historico(cliente, auth_admin, pagamento_id)[0]["usuario"] == nome


def test_so_a_equipe_do_financeiro_ve_o_historico(cliente, conta, pagamento_id):
    for perfil in ("instrutor", "aluno"):
        _, auth = conta(perfil)
        assert cliente.get(f"/pagamentos/{pagamento_id}/historico", headers=auth).status_code == 403
