"""Primeiro acesso: aluno cadastrado pela recepção/administrador cria a senha pelo link enviado ao e-mail da ficha."""
from datetime import datetime, timedelta, timezone

import pytest

from app.reflexao import tabela
from app.services import primeiro_acesso, recuperacao
from conftest import SENHA, gerar_cpf

NOVA = "minha-senha-nova-1"


@pytest.fixture
def enviados(monkeypatch):
    caixa = []
    falso = lambda para, assunto, texto: caixa.append((para, assunto, texto))  # noqa: E731
    monkeypatch.setattr(primeiro_acesso, "enviar_email", falso)
    return caixa


@pytest.fixture
def ficha(cliente, conta, plano_id):
    """Aluno cadastrado pela recepção (com plano), ainda sem conta no app. Devolve o JSON da ficha."""
    _, recepcao = conta("recepcao")

    def criar(email="Joana.Silva@Teste.com", n=500):
        r = cliente.post("/alunos", json={"nome": "Joana Silva", "email": email, "cpf": gerar_cpf(n),
                                          "plano_id": plano_id}, headers=recepcao)
        assert r.status_code == 201, r.text
        return r.json()
    return criar


def _token(enviados) -> str:
    return enviados[-1][2].split("token=")[1].split()[0]


def _pedir(cliente, email):
    return cliente.post("/auth/primeiro-acesso", json={"email": email})


def test_aluno_da_recepcao_cria_a_senha_e_entra(cliente, db, ficha, enviados):
    f = ficha()
    assert f["tem_conta"] is False
    r = _pedir(cliente, "joana.silva@teste.com")
    assert r.status_code == 200
    para, assunto, texto = enviados[-1]
    assert para.lower() == "joana.silva@teste.com" and "crie sua senha" in assunto and "/criar-senha?token=" in texto

    r = cliente.post("/auth/criar-senha", json={"token": _token(enviados), "senha": NOVA})
    assert r.status_code == 201, r.text
    assert r.json()["usuario"]["perfil"] == "aluno"
    auth = {"Authorization": f"Bearer {r.json()['access_token']}"}
    resumo = cliente.get("/meu/resumo", headers=auth).json()
    assert resumo["vinculado"] and resumo["numero_matricula"] == f["numero_matricula"]  # ligada à ficha certa
    assert resumo["matricula"]["status"] == "ativa"                                     # com o plano da recepção
    login = cliente.post("/auth/login", json={"email": "JOANA.SILVA@teste.com", "senha": NOVA, "acesso": "aluno"})
    assert login.status_code == 200
    alu = tabela("alunos")
    assert db.execute(alu.select().where(alu.c.id == f["id"])).first().usuario_id is not None


def test_resposta_igual_para_email_com_e_sem_cadastro(cliente, ficha, enviados):
    """Não dá para descobrir quem é aluno da academia pelo primeiro acesso."""
    ficha()
    com = _pedir(cliente, "joana.silva@teste.com")
    sem = _pedir(cliente, "ninguem@teste.com")
    assert com.status_code == sem.status_code == 200 and com.json() == sem.json()
    assert [e[0].lower() for e in enviados] == ["joana.silva@teste.com"]  # só quem tem ficha recebe


def test_quem_ja_tem_conta_recebe_link_de_definir_senha(cliente, conta, enviados, monkeypatch):
    """Conta criada pelo administrador (com senha provisória): o primeiro acesso vira troca de senha."""
    u, _ = conta("aluno", email="provisoria@teste.com")
    _pedir(cliente, "provisoria@teste.com")
    assert len(enviados) == 1 and "defina sua senha" in enviados[0][1] and "/redefinir-senha?token=" in enviados[0][2]
    r = cliente.post("/auth/redefinir-senha", json={"token": _token(enviados), "senha": NOVA})
    assert r.status_code == 200
    assert cliente.post("/auth/login", json={"email": u.email, "senha": NOVA}).status_code == 200
    assert cliente.post("/auth/login", json={"email": u.email, "senha": SENHA}).status_code == 401


def test_link_e_de_uso_unico(cliente, ficha, enviados):
    ficha()
    _pedir(cliente, "joana.silva@teste.com")
    token = _token(enviados)
    assert cliente.post("/auth/criar-senha", json={"token": token, "senha": NOVA}).status_code == 201
    assert cliente.post("/auth/criar-senha", json={"token": token, "senha": "outra-senha-99"}).status_code == 400


def test_link_vencido_ou_inventado_nao_cria_conta(cliente, db, ficha, enviados):
    f = ficha()
    _pedir(cliente, "joana.silva@teste.com")
    tok = tabela("primeiro_acesso_tokens")
    db.execute(tok.update().values(expira_em=datetime.now(timezone.utc) - timedelta(minutes=1)))
    db.commit()
    assert cliente.post("/auth/criar-senha", json={"token": _token(enviados), "senha": NOVA}).status_code == 400
    assert cliente.post("/auth/criar-senha", json={"token": "y" * 43, "senha": NOVA}).status_code == 400
    alu = tabela("alunos")
    assert db.execute(alu.select().where(alu.c.id == f["id"])).first().usuario_id is None


def test_novo_pedido_invalida_o_link_anterior(cliente, ficha, enviados, monkeypatch):
    ficha()
    _pedir(cliente, "joana.silva@teste.com")
    primeiro = _token(enviados)
    _pedir(cliente, "joana.silva@teste.com")
    assert cliente.post("/auth/criar-senha", json={"token": primeiro, "senha": NOVA}).status_code == 400
    assert cliente.post("/auth/criar-senha", json={"token": _token(enviados), "senha": NOVA}).status_code == 201


def test_ficha_que_ganhou_conta_no_meio_tempo(cliente, ficha, enviados):
    """O aluno pediu o link e, antes de clicar, se cadastrou pelo app com e-mail e CPF da ficha."""
    f = ficha()
    _pedir(cliente, "joana.silva@teste.com")
    token = _token(enviados)
    cad = cliente.post("/auth/cadastro", json={"nome": "Joana Silva", "email": "joana.silva@teste.com",
                                               "senha": SENHA, "cpf": f["cpf"]})
    assert cad.status_code == 201
    assert cliente.post("/auth/criar-senha", json={"token": token, "senha": NOVA}).status_code == 409


def test_senha_curta_e_recusada(cliente, ficha, enviados):
    ficha()
    _pedir(cliente, "joana.silva@teste.com")
    assert cliente.post("/auth/criar-senha", json={"token": _token(enviados), "senha": "curta"}).status_code == 422


def test_ficha_sem_email_ou_duplicada_nao_recebe_nada(cliente, ficha, db, enviados):
    alu = tabela("alunos")
    db.execute(alu.insert().values(nome="Sem Email", cpf=gerar_cpf(601)))
    db.execute(alu.insert().values(nome="Dup Um", email="dup@teste.com", cpf=gerar_cpf(602)))
    db.execute(alu.insert().values(nome="Dup Dois", email="DUP@teste.com", cpf=gerar_cpf(603)))
    db.commit()
    assert _pedir(cliente, "dup@teste.com").status_code == 200
    assert enviados == []  # duas fichas com o mesmo e-mail: a recepção precisa corrigir antes


def test_pedidos_tem_limite(cliente, ficha, enviados):
    ficha()
    for _ in range(3):
        assert _pedir(cliente, "joana.silva@teste.com").status_code == 200
    assert _pedir(cliente, "joana.silva@teste.com").status_code == 429


def test_token_guardado_so_como_hash(cliente, ficha, db, enviados):
    ficha()
    _pedir(cliente, "joana.silva@teste.com")
    guardado = db.execute(tabela("primeiro_acesso_tokens").select()).first().token_hash
    assert guardado != _token(enviados) and len(guardado) == 64


def test_conta_da_equipe_nao_vira_aluno_pelo_primeiro_acesso(cliente, conta, enviados, monkeypatch):
    """E-mail de uma conta da equipe: recebe só o link de senha da própria conta (sem conta nova de aluno)."""
    monkeypatch.setattr(recuperacao, "enviar_email", lambda *a: None)
    conta("recepcao", email="equipe@teste.com")
    _pedir(cliente, "equipe@teste.com")
    assert len(enviados) == 1 and "/redefinir-senha?token=" in enviados[0][2]
