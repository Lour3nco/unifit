"""Tela "Meu perfil" (todos os perfis): dados, foto, troca de senha e troca de e-mail com confirmação."""
import io
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image

from app import limite
from app.reflexao import tabela
from app.services import perfil as perfil_svc
from conftest import SENHA, aluno_id_de

PERFIS = ("administrador", "recepcao", "instrutor", "aluno")


@pytest.fixture
def enviados(monkeypatch):
    """E-mails "enviados" durante o teste: lista de (para, assunto, texto)."""
    caixa = []
    monkeypatch.setattr(perfil_svc, "enviar_email", lambda para, assunto, texto: caixa.append((para, assunto, texto)))
    return caixa


def _imagem(formato="PNG", tamanho=(800, 600), cor=(200, 30, 30), **extra) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", tamanho, cor).save(buf, formato, **extra)
    return buf.getvalue()


def _enviar(cliente, auth, dados, nome="foto.png", tipo="image/png"):
    return cliente.put("/perfil/foto", files={"foto": (nome, dados, tipo)}, headers=auth)


# ---------------------------------------------------------------- dados

@pytest.mark.parametrize("perfil", PERFIS)
def test_todos_os_perfis_tem_perfil(cliente, conta, perfil):
    u, auth = conta(perfil)
    r = cliente.get("/perfil", headers=auth)
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["email"] == u.email and corpo["perfil"] == perfil and corpo["foto_versao"] is None
    assert (corpo["aluno"] is not None) == (perfil == "aluno")
    assert "senha" not in r.text and "$2b$" not in r.text


def test_equipe_troca_o_nome(cliente, conta):
    _, auth = conta("recepcao")
    r = cliente.put("/perfil", json={"nome": "  Maria da Recepção "}, headers=auth)
    assert r.status_code == 200 and r.json()["nome"] == "Maria da Recepção"
    assert cliente.get("/auth/me", headers=auth).json()["nome"] == "Maria da Recepção"


def test_aluno_salva_dados_e_a_ficha_acompanha(cliente, conta, db):
    u, auth = conta("aluno")
    r = cliente.put("/perfil", json={"nome": "Ana Souza", "telefone": "11988887777", "altura_cm": 170,
                                     "peso_kg": 65.5, "sexo": "F", "data_nascimento": "2000-05-10"}, headers=auth)
    assert r.status_code == 200, r.text
    assert r.json()["aluno"]["telefone"] == "11988887777"
    alu = tabela("alunos")
    ficha = db.execute(alu.select().where(alu.c.id == aluno_id_de(db, u))).first()
    assert ficha.nome == "Ana Souza" and float(ficha.peso_kg) == 65.5


def test_cpf_ja_preenchido_nao_muda_pelo_app(cliente, conta, db):
    u, auth = conta("aluno")
    cpf_atual = cliente.get("/perfil", headers=auth).json()["aluno"]["cpf"]
    outro = "52998224725"
    for rota, corpo in (("/perfil", {"nome": u.nome, "cpf": outro}), ("/meu/dados", {"cpf": outro})):
        r = cliente.put(rota, json=corpo, headers=auth)
        assert r.status_code == 400 and "recepção" in r.json()["detail"], rota
    r = cliente.put("/perfil", json={"nome": u.nome, "telefone": "11911112222"}, headers=auth)  # sem CPF: mantém
    assert r.status_code == 200 and r.json()["aluno"]["cpf"] == cpf_atual


def test_nome_invalido_e_recusado(cliente, conta):
    _, auth = conta("instrutor")
    assert cliente.put("/perfil", json={"nome": "A"}, headers=auth).status_code == 422
    assert cliente.put("/perfil", json={"nome": "x" * 121}, headers=auth).status_code == 422


# ---------------------------------------------------------------- foto

def test_envia_troca_e_remove_foto(cliente, conta):
    _, auth = conta("instrutor")
    r = _enviar(cliente, auth, _imagem("PNG"))
    assert r.status_code == 200 and r.json()["foto_versao"]
    assert cliente.get("/auth/me", headers=auth).json()["foto_versao"] == r.json()["foto_versao"]
    foto = cliente.get("/perfil/foto", headers=auth)
    assert foto.status_code == 200 and foto.headers["content-type"] == "image/webp"
    assert foto.headers["x-content-type-options"] == "nosniff"
    with Image.open(io.BytesIO(foto.content)) as img:
        assert img.format == "WEBP" and img.size == (256, 256)  # recortada e reduzida no servidor
    assert _enviar(cliente, auth, _imagem("JPEG"), "nova.jpg", "image/jpeg").status_code == 200
    assert cliente.delete("/perfil/foto", headers=auth).status_code == 200
    assert cliente.get("/perfil/foto", headers=auth).status_code == 404
    assert cliente.get("/auth/me", headers=auth).json()["foto_versao"] is None


def test_foto_sai_sem_metadados_gps(cliente, conta):
    """A foto do celular traz EXIF (GPS, modelo do aparelho). O servidor regrava a imagem e descarta tudo."""
    _, auth = conta("aluno")
    exif = Image.Exif()
    exif[0x010F] = "CameraFabricante"           # Make
    exif[0x8825] = {1: "S", 2: (23.0, 33.0, 0.0)}  # GPSInfo
    original = _imagem("JPEG", exif=exif.tobytes())
    assert b"CameraFabricante" in original
    assert _enviar(cliente, auth, original, "celular.jpg", "image/jpeg").status_code == 200
    gravada = cliente.get("/perfil/foto", headers=auth).content
    assert b"CameraFabricante" not in gravada and b"Exif" not in gravada
    with Image.open(io.BytesIO(gravada)) as img:
        assert not img.getexif()


@pytest.mark.parametrize("nome,dados", [
    ("foto.png", b"isto nao e uma imagem"),                                     # extensão mentindo
    ("foto.png", b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"),  # SVG com script
    ("foto.jpg", b"<?php system($_GET['c']); ?>"),                              # script disfarçado
    ("foto.gif", None),                                                         # formato fora da lista
    ("foto.png", None),                                                         # PNG truncado (corrompido)
])
def test_foto_recusa_arquivo_que_nao_e_imagem_aceita(cliente, conta, nome, dados):
    _, auth = conta("aluno")
    if dados is None and nome.endswith(".gif"):
        dados = _imagem("GIF")
    elif dados is None:
        dados = _imagem("PNG")[:200]
    r = _enviar(cliente, auth, dados, nome)
    assert r.status_code == 422, r.text
    assert cliente.get("/perfil/foto", headers=auth).status_code == 404


def test_foto_maior_que_2mb_e_recusada(cliente, conta):
    _, auth = conta("recepcao")
    grande = _imagem("PNG") + b"\0" * (2 * 1024 * 1024)
    assert _enviar(cliente, auth, grande).status_code == 413


def test_bomba_de_descompressao_e_recusada(cliente, conta):
    """PNG pequeno no disco (poucos KB) que abriria como 100 milhões de pixels e esgotaria a memória."""
    _, auth = conta("administrador")
    buf = io.BytesIO()
    Image.new("1", (10_000, 10_000)).save(buf, "PNG", optimize=True)
    assert len(buf.getvalue()) < 2 * 1024 * 1024
    assert _enviar(cliente, auth, buf.getvalue()).status_code == 422


def test_png_transparente_vira_foto_valida(cliente, conta):
    _, auth = conta("instrutor")
    buf = io.BytesIO()
    Image.new("RGBA", (300, 300), (0, 0, 0, 0)).save(buf, "PNG")
    assert _enviar(cliente, auth, buf.getvalue()).status_code == 200


# ---------------------------------------------------------------- senha

def test_troca_senha_exige_a_senha_atual(cliente, conta, enviados):
    u, auth = conta("recepcao")
    r = cliente.post("/perfil/senha", json={"senha_atual": "errada-123", "nova_senha": "nova-senha-forte"},
                     headers=auth)
    assert r.status_code == 400 and enviados == []
    assert cliente.post("/auth/login", json={"email": u.email, "senha": SENHA}).status_code == 200


def test_troca_senha_mantem_este_aparelho_e_derruba_os_outros(cliente, conta, enviados):
    u, auth = conta("aluno")
    outro_aparelho = cliente.post("/auth/login", json={"email": u.email, "senha": SENHA}).json()["access_token"]
    r = cliente.post("/perfil/senha", json={"senha_atual": SENHA, "nova_senha": "nova-senha-forte"}, headers=auth)
    assert r.status_code == 200
    novo = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert cliente.get("/auth/me", headers=novo).status_code == 200                # este aparelho segue logado
    assert cliente.get("/auth/me", headers=auth).status_code == 401                # token antigo caiu
    assert cliente.get("/auth/me", headers={"Authorization": f"Bearer {outro_aparelho}"}).status_code == 401
    assert cliente.post("/auth/login", json={"email": u.email, "senha": SENHA}).status_code == 401
    assert cliente.post("/auth/login", json={"email": u.email, "senha": "nova-senha-forte"}).status_code == 200
    assert [e[0] for e in enviados] == [u.email] and "senha foi alterada" in enviados[0][1]


def test_nova_senha_igual_a_atual_e_recusada(cliente, conta):
    _, auth = conta("instrutor")
    r = cliente.post("/perfil/senha", json={"senha_atual": SENHA, "nova_senha": SENHA}, headers=auth)
    assert r.status_code == 400


def test_nova_senha_curta_e_recusada(cliente, conta):
    _, auth = conta("instrutor")
    assert cliente.post("/perfil/senha", json={"senha_atual": SENHA, "nova_senha": "curta"}, headers=auth).status_code == 422


def test_chutar_a_senha_atual_tem_o_mesmo_limite_do_login(cliente, conta):
    """Celular desbloqueado nas mãos de outra pessoa: ela não testa senhas à vontade pela tela de perfil."""
    _, auth = conta("administrador")
    for i in range(limite.MAX_POR_EMAIL):
        cliente.post("/perfil/senha", json={"senha_atual": f"chute-{i}", "nova_senha": "nova-senha-forte"}, headers=auth)
    r = cliente.post("/perfil/senha", json={"senha_atual": SENHA, "nova_senha": "nova-senha-forte"}, headers=auth)
    assert r.status_code == 429


# ---------------------------------------------------------------- e-mail

def _link(enviados) -> str:
    return enviados[-1][2].split("token=")[1].split()[0]


def test_troca_de_email_so_vale_depois_da_confirmacao(cliente, conta, db, enviados):
    u, auth = conta("aluno")
    antigo = u.email
    r = cliente.post("/perfil/email", json={"novo_email": "Novo.Email@Teste.com", "senha_atual": SENHA}, headers=auth)
    assert r.status_code == 200 and r.json()["email_pendente"] == "novo.email@teste.com"
    assert enviados[-1][0] == "novo.email@teste.com"                       # o link vai para o NOVO e-mail
    perfil = cliente.get("/perfil", headers=auth).json()
    assert perfil["email"] == antigo and perfil["email_pendente"] == "novo.email@teste.com"  # ainda não mudou

    r = cliente.post("/auth/confirmar-email", json={"token": _link(enviados)})
    assert r.status_code == 200
    assert enviados[-1][0] == antigo and "alterado" in enviados[-1][1]     # o antigo é avisado
    assert cliente.post("/auth/login", json={"email": "novo.email@teste.com", "senha": SENHA}).status_code == 200
    assert cliente.post("/auth/login", json={"email": antigo, "senha": SENHA}).status_code == 401
    alu = tabela("alunos")
    assert db.execute(alu.select().where(alu.c.id == aluno_id_de(db, u))).first().email == "novo.email@teste.com"
    assert cliente.get("/auth/me", headers=auth).status_code == 200        # a sessão atual continua


def test_troca_de_email_exige_a_senha_atual(cliente, conta, enviados):
    _, auth = conta("recepcao")
    r = cliente.post("/perfil/email", json={"novo_email": "x@teste.com", "senha_atual": "errada"}, headers=auth)
    assert r.status_code == 400 and enviados == []


def test_nao_troca_para_email_de_outra_conta(cliente, conta, enviados):
    outra, _ = conta("instrutor")
    _, auth = conta("aluno")
    r = cliente.post("/perfil/email", json={"novo_email": outra.email.upper(), "senha_atual": SENHA}, headers=auth)
    assert r.status_code == 409 and enviados == []


def test_link_de_confirmacao_e_de_uso_unico(cliente, conta, enviados):
    _, auth = conta("instrutor")
    cliente.post("/perfil/email", json={"novo_email": "unico@teste.com", "senha_atual": SENHA}, headers=auth)
    token = _link(enviados)
    assert cliente.post("/auth/confirmar-email", json={"token": token}).status_code == 200
    assert cliente.post("/auth/confirmar-email", json={"token": token}).status_code == 400


def test_link_vencido_ou_inventado_nao_troca(cliente, conta, db, enviados):
    u, auth = conta("aluno")
    cliente.post("/perfil/email", json={"novo_email": "vencido@teste.com", "senha_atual": SENHA}, headers=auth)
    trocas = tabela("email_trocas")
    db.execute(trocas.update().values(expira_em=datetime.now(timezone.utc) - timedelta(minutes=1)))
    db.commit()
    assert cliente.post("/auth/confirmar-email", json={"token": _link(enviados)}).status_code == 400
    assert cliente.post("/auth/confirmar-email", json={"token": "x" * 43}).status_code == 400
    assert cliente.get("/perfil", headers=auth).json()["email"] == u.email


def test_novo_pedido_invalida_o_link_anterior(cliente, conta, enviados):
    _, auth = conta("recepcao")
    cliente.post("/perfil/email", json={"novo_email": "primeiro@teste.com", "senha_atual": SENHA}, headers=auth)
    primeiro = _link(enviados)
    cliente.post("/perfil/email", json={"novo_email": "segundo@teste.com", "senha_atual": SENHA}, headers=auth)
    assert cliente.post("/auth/confirmar-email", json={"token": primeiro}).status_code == 400
    assert cliente.post("/auth/confirmar-email", json={"token": _link(enviados)}).status_code == 200


def test_email_ocupado_no_meio_tempo_nao_e_tomado(cliente, conta, enviados):
    _, auth = conta("aluno")
    cliente.post("/perfil/email", json={"novo_email": "disputado@teste.com", "senha_atual": SENHA}, headers=auth)
    token = _link(enviados)
    conta("recepcao", email="disputado@teste.com")  # alguém criou conta com esse e-mail antes do clique
    assert cliente.post("/auth/confirmar-email", json={"token": token}).status_code == 409


def test_token_de_troca_guardado_so_como_hash(cliente, conta, db, enviados):
    _, auth = conta("aluno")
    cliente.post("/perfil/email", json={"novo_email": "hash@teste.com", "senha_atual": SENHA}, headers=auth)
    guardado = db.execute(tabela("email_trocas").select()).first().token_hash
    assert guardado != _link(enviados) and len(guardado) == 64
