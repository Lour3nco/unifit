"""Próximos passos 1 a 4 da seção 12.2: auditoria de matrículas, planos e usuários, tela de consulta da
auditoria, paginação no servidor e exportação em CSV."""
import csv
import io
from datetime import timedelta

import pytest

from app.reflexao import tabela
from app.services.academia import criar_matricula, hoje
from app.services.exportacao import celula_segura
from conftest import SENHA, aluno_id_de, gerar_cpf, mudar_vencimento


@pytest.fixture
def admin(conta):
    return conta("administrador")


@pytest.fixture
def recepcao(conta):
    return conta("recepcao")


def _auditoria(cliente, auth, **filtros):
    r = cliente.get("/auditoria", params=filtros, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def _plano(cliente, auth, nome="Trimestral", valor=300):
    r = cliente.post("/planos", json={"nome": nome, "valor": valor, "duracao_dias": 90}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _ler_csv(resposta) -> list[list[str]]:
    assert resposta.headers["content-type"].startswith("text/csv")
    texto = resposta.content.decode("utf-8")
    assert texto.startswith("﻿")  # BOM: o Excel abre com acentos
    return list(csv.reader(io.StringIO(texto[1:]), delimiter=";"))


# ---------------------------------------------------------------- 2. auditoria de planos, matrículas e usuários

def test_criar_e_alterar_plano_ficam_registrados(cliente, admin):
    autor, auth = admin
    plano_id = _plano(cliente, auth)
    cliente.put(f"/planos/{plano_id}", json={"nome": "Trimestral", "valor": 330, "duracao_dias": 90, "ativo": False},
                headers=auth)
    itens = _auditoria(cliente, auth)["itens"]
    assert [(i["acao"], i["entidade_id"], i["usuario"]) for i in itens] == [
        ("plano.alterar", plano_id, autor.nome), ("plano.criar", plano_id, autor.nome)]
    assert itens[0]["detalhe"] == "Valor: 300.0 → 330.0; À venda: sim → não"
    assert itens[0]["acao_rotulo"] == "Alterou plano" and itens[0]["entidade"] == "plano"


def test_alterar_plano_sem_mudar_nada_registra_sem_detalhe(cliente, admin):
    _, auth = admin
    plano_id = _plano(cliente, auth)
    cliente.put(f"/planos/{plano_id}", json={"nome": "Trimestral", "valor": 300, "duracao_dias": 90}, headers=auth)
    assert _auditoria(cliente, auth, acao="plano.alterar")["itens"][0]["detalhe"] is None


def test_matricula_e_mudanca_de_situacao_ficam_registradas(cliente, conta, db, plano_id, recepcao, admin):
    aluno, _ = conta("aluno")
    autor, auth = recepcao
    r = cliente.post("/matriculas", json={"aluno_id": aluno_id_de(db, aluno), "plano_id": plano_id}, headers=auth)
    assert r.status_code == 201, r.text
    mat_id = db.execute(tabela("matriculas").select()).first().id
    cliente.patch(f"/matriculas/{mat_id}", json={"status": "trancada"}, headers=auth)
    itens = _auditoria(cliente, admin[1])["itens"]
    assert [(i["acao"], i["entidade_id"]) for i in itens] == [("matricula.situacao", mat_id), ("matricula.criar", mat_id)]
    assert itens[0]["detalhe"] == "Situação: ativa → trancada" and itens[1]["detalhe"].endswith("no plano Mensal")
    assert {i["usuario"] for i in itens} == {autor.nome}


def test_aluno_novo_da_recepcao_e_plano_contratado_pelo_app_ficam_registrados(cliente, conta, plano_id, recepcao, admin):
    r = cliente.post("/alunos", json={"nome": "Bia Lima", "cpf": gerar_cpf(901), "plano_id": plano_id},
                     headers=recepcao[1])
    assert r.status_code == 201
    aluno, auth_aluno = conta("aluno")
    assert cliente.post("/meu/matricula", json={"plano_id": plano_id}, headers=auth_aluno).status_code == 201
    itens = _auditoria(cliente, admin[1], acao="matricula.criar")["itens"]
    assert [i["usuario"] for i in itens] == [aluno.nome, recepcao[0].nome]
    assert "pelo app" in itens[0]["detalhe"] and "aluno novo" in itens[1]["detalhe"]


def test_acao_recusada_nao_fica_registrada(cliente, conta, db, plano_id, recepcao, admin):
    aluno, _ = conta("aluno")
    criar_matricula(db, aluno_id_de(db, aluno), plano_id)  # já tem plano ativo
    r = cliente.post("/matriculas", json={"aluno_id": aluno_id_de(db, aluno), "plano_id": plano_id}, headers=recepcao[1])
    assert r.status_code == 409
    assert _auditoria(cliente, admin[1])["total"] == 0


def test_criar_aprovar_e_rebaixar_usuario_ficam_registrados(cliente, admin):
    _, auth = admin
    novo = cliente.post("/usuarios", json={"nome": "Caio", "email": "caio@teste.com", "senha": SENHA,
                                           "perfil": "instrutor"}, headers=auth).json()
    cliente.patch(f"/usuarios/{novo['id']}", json={"ativo": False, "perfil": "recepcao"}, headers=auth)
    cliente.patch(f"/usuarios/{novo['id']}", json={"ativo": False}, headers=auth)  # nada muda: não registra
    itens = _auditoria(cliente, auth)["itens"]
    assert [(i["acao"], i["detalhe"]) for i in itens] == [
        ("usuario.alterar", "caio@teste.com: Perfil: instrutor → recepcao; Ativo: sim → não"),
        ("usuario.criar", "caio@teste.com como instrutor")]


# ---------------------------------------------------------------- 3. tela de consulta da auditoria

def test_filtros_e_paginacao_da_auditoria(cliente, conta, admin):
    autor, auth = admin
    _, auth_outro = conta("administrador")
    for i in range(3):
        _plano(cliente, auth, nome=f"Plano {i}")
    _plano(cliente, auth_outro, nome="Do outro")
    assert _auditoria(cliente, auth)["total"] == 4
    so_meus = _auditoria(cliente, auth, usuario_id=autor.id, por_pagina=2)
    assert (so_meus["total"], len(so_meus["itens"]), so_meus["pagina"]) == (3, 2, 1)
    segunda = _auditoria(cliente, auth, usuario_id=autor.id, por_pagina=2, pagina=2)["itens"]
    assert len(segunda) == 1 and segunda[0]["id"] not in {i["id"] for i in so_meus["itens"]}
    assert _auditoria(cliente, auth, acao="plano.alterar")["total"] == 0
    assert _auditoria(cliente, auth, de=str(hoje()), ate=str(hoje()))["total"] == 4
    assert _auditoria(cliente, auth, ate=str(hoje() - timedelta(days=1)))["total"] == 0


def test_opcoes_dos_filtros(cliente, admin):
    autor, auth = admin
    _plano(cliente, auth)
    opcoes = cliente.get("/auditoria/opcoes", headers=auth).json()
    assert opcoes["usuarios"] == [{"id": autor.id, "nome": autor.nome}]
    assert {"codigo": "matricula.situacao", "rotulo": "Mudou a situação da matrícula"} in opcoes["acoes"]


@pytest.mark.parametrize("filtros", [{"acao": "apagou.tudo"}, {"de": "2026-12-10", "ate": "2026-12-01"},
                                     {"por_pagina": 500}, {"pagina": 0}])
def test_filtro_invalido_da_auditoria(cliente, admin, filtros):
    assert cliente.get("/auditoria", params=filtros, headers=admin[1]).status_code == 422


@pytest.mark.parametrize("perfil", ["recepcao", "instrutor", "aluno"])
def test_so_o_administrador_consulta_a_auditoria(cliente, conta, perfil):
    _, auth = conta(perfil)
    assert cliente.get("/auditoria", headers=auth).status_code == 403


# ---------------------------------------------------------------- 4. paginação no servidor

def _fichas(db, n, prefixo="Aluno"):
    alu = tabela("alunos")
    for i in range(n):
        db.execute(alu.insert().values(nome=f"{prefixo} {i:02d}", cpf=gerar_cpf(500 + i)))
    db.commit()


def test_lista_de_alunos_paginada_sem_repetir_nem_perder_ninguem(cliente, db, recepcao):
    _fichas(db, 25)
    vistos = []
    for numero in (1, 2, 3):
        r = cliente.get("/alunos", params={"pagina": numero, "por_pagina": 10}, headers=recepcao[1]).json()
        assert r["total"] == 25 and r["pagina"] == numero
        vistos += [a["nome"] for a in r["itens"]]
    assert vistos == [f"Aluno {i:02d}" for i in range(25)]  # em ordem, sem repetição e sem faltar


def test_alunos_acima_do_antigo_limite_de_200_aparecem(cliente, db, recepcao):
    _fichas(db, 205)
    r = cliente.get("/alunos", params={"pagina": 3, "por_pagina": 100}, headers=recepcao[1]).json()
    assert r["total"] == 205 and len(r["itens"]) == 5


def test_situacao_do_aluno_calculada_no_servidor(cliente, conta, db, plano_id, recepcao):
    em_dia, _ = conta("aluno")
    criar_matricula(db, aluno_id_de(db, em_dia), plano_id)
    devendo, _ = conta("aluno")
    criar_matricula(db, aluno_id_de(db, devendo), plano_id)
    mudar_vencimento(db, aluno_id_de(db, devendo), 5)
    conta("aluno")  # nunca matriculado
    auth = recepcao[1]
    r = cliente.get("/alunos", headers=auth).json()
    assert r["contagem"] == {"todos": 3, "ativo": 1, "pendente": 1, "inativo": 1}
    assert {a["nome"]: a["categoria"] for a in r["itens"]}[devendo.nome] == "pendente"
    ativos = cliente.get("/alunos", params={"situacao": "ativo"}, headers=auth).json()
    assert [a["nome"] for a in ativos["itens"]] == [em_dia.nome] and ativos["total"] == 1
    assert ativos["contagem"]["todos"] == 3  # a contagem é da busca inteira, não do filtro


def test_mensalidades_e_matriculas_paginadas(cliente, conta, db, plano_id, recepcao):
    for _ in range(3):
        aluno, _ = conta("aluno")
        criar_matricula(db, aluno_id_de(db, aluno), plano_id)
    auth = recepcao[1]
    pagamentos = cliente.get("/pagamentos", params={"por_pagina": 2}, headers=auth).json()
    assert (pagamentos["total"], len(pagamentos["itens"])) == (3, 2) and "resumo" in pagamentos
    matriculas = cliente.get("/matriculas", params={"por_pagina": 2, "pagina": 2}, headers=auth).json()
    assert (matriculas["total"], len(matriculas["itens"])) == (3, 1)


@pytest.mark.parametrize("rota", ["/alunos", "/pagamentos", "/matriculas"])
def test_pagina_grande_demais_e_recusada(cliente, recepcao, rota):
    assert cliente.get(rota, params={"por_pagina": 101}, headers=recepcao[1]).status_code == 422


# ---------------------------------------------------------------- 1. exportação CSV

def test_exporta_o_financeiro_inteiro_e_nao_so_a_pagina(cliente, conta, db, plano_id, recepcao):
    for _ in range(3):
        aluno, _ = conta("aluno")
        criar_matricula(db, aluno_id_de(db, aluno), plano_id)
    r = cliente.get("/pagamentos/exportar.csv", headers=recepcao[1])
    linhas = _ler_csv(r)
    assert linhas[0][:5] == ["Aluno", "Plano", "Vencimento", "Valor (R$)", "Situação"]
    assert len(linhas) == 4 and linhas[1][3] == "120,00" and linhas[1][4] == "Pendente"
    assert 'filename="financeiro-unifit.csv"' in r.headers["content-disposition"]


def test_exportacao_respeita_o_filtro(cliente, conta, db, plano_id, recepcao):
    aluno, _ = conta("aluno")
    criar_matricula(db, aluno_id_de(db, aluno), plano_id)
    vazio = _ler_csv(cliente.get("/pagamentos/exportar.csv", params={"situacao": "pago"}, headers=recepcao[1]))
    assert len(vazio) == 1  # só o cabeçalho
    alunos = _ler_csv(cliente.get("/alunos/exportar.csv", params={"situacao": "ativo"}, headers=recepcao[1]))
    assert [l[1] for l in alunos[1:]] == [aluno.nome] and alunos[1][6] == "Ativo"


def test_exportacao_neutraliza_formula_no_nome(cliente, db, recepcao):
    """S8: nome digitado pelo próprio aluno não vira fórmula no Excel da recepção."""
    alu = tabela("alunos")
    db.execute(alu.insert().values(nome='=HYPERLINK("http://site-malicioso","Clique")', cpf=gerar_cpf(999)))
    db.commit()
    linhas = _ler_csv(cliente.get("/alunos/exportar.csv", headers=recepcao[1]))
    assert linhas[1][1].startswith("'=HYPERLINK")


@pytest.mark.parametrize("valor,esperado", [("=1+1", "'=1+1"), ("@SOMA(A1)", "'@SOMA(A1)"), ("-2+3", "'-2+3"), ("-25", "-25"),
                                            ("+55 (11) 98888-7777", "+55 (11) 98888-7777"), ("Ana", "Ana"),
                                            (None, "")])
def test_celula_segura(valor, esperado):
    assert celula_segura(valor) == esperado


@pytest.mark.parametrize("perfil,rota", [("instrutor", "/pagamentos/exportar.csv"), ("aluno", "/alunos/exportar.csv"),
                                         ("aluno", "/pagamentos/exportar.csv")])
def test_exportacao_respeita_as_permissoes(cliente, conta, perfil, rota):
    _, auth = conta(perfil)
    assert cliente.get(rota, headers=auth).status_code == 403
