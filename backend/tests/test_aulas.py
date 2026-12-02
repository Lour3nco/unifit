"""Aulas & Agenda: grade de segunda a domingo, edição e arquivamento, e os indicadores de aulas no Dashboard e
nos Relatórios (próximos passos 1 e 7 da Sprint 06)."""
from datetime import timedelta

import pytest

from app.services.academia import criar_matricula, hoje
from app.services.aulas import segunda
from conftest import aluno_id_de

DOMINGO = 6


@pytest.fixture
def recepcao(conta):
    return conta("recepcao")[1]


@pytest.fixture
def admin(conta):
    return conta("administrador")[1]


def _criar_aula(cliente, auth, dia, capacidade=10, nome="Zumba", instrutor_id=None):
    r = cliente.post("/aulas", json={"nome": nome, "dia_semana": dia, "hora_inicio": "07:00", "hora_fim": "08:00",
                                     "capacidade": capacidade, "instrutor_id": instrutor_id}, headers=auth)
    assert r.status_code == 201, r.text
    return max(a["id"] for a in r.json())  # a rota devolve a lista de aulas; a recém-criada tem o maior id


def _semana(cliente, auth, data=None):
    return cliente.get("/aulas/semana", params={"data": str(data or hoje())}, headers=auth).json()


def _aluno_com_plano(conta, db, plano_id):
    u, auth = conta("aluno")
    criar_matricula(db, aluno_id_de(db, u), plano_id)
    return auth


# ---------------------------------------------------------------- grade

def test_aula_de_domingo_aparece_na_grade_com_a_data_do_domingo(cliente, recepcao):
    aula_id = _criar_aula(cliente, recepcao, DOMINGO, nome="Yoga de domingo")
    semana = _semana(cliente, recepcao)
    domingo = segunda(hoje()) + timedelta(days=6)
    assert semana["fim"] == str(domingo)
    item = next(a for a in semana["aulas"] if a["aula_id"] == aula_id)
    assert item["dia_semana"] == DOMINGO and item["data"] == str(domingo)


def test_grade_traz_os_dados_que_o_formulario_de_edicao_precisa(cliente, conta, admin):
    instrutor, _ = conta("instrutor")
    aula_id = _criar_aula(cliente, admin, 2, capacidade=15, instrutor_id=instrutor.id)
    item = next(a for a in _semana(cliente, admin)["aulas"] if a["aula_id"] == aula_id)
    assert {k: item[k] for k in ("nome", "instrutor_id", "dia_semana", "hora_inicio", "hora_fim", "capacidade")} == {
        "nome": "Zumba", "instrutor_id": instrutor.id, "dia_semana": 2, "hora_inicio": "07:00",
        "hora_fim": "08:00", "capacidade": 15}


def test_editar_aula_altera_a_mesma_aula_sem_criar_outra(cliente, recepcao):
    aula_id = _criar_aula(cliente, recepcao, 1)
    r = cliente.put(f"/aulas/{aula_id}", json={"nome": "Zumba avançada", "dia_semana": DOMINGO,
                                               "hora_inicio": "09:00", "hora_fim": "10:30", "capacidade": 25},
                    headers=recepcao)
    assert r.status_code == 200, r.text
    aulas = _semana(cliente, recepcao)["aulas"]
    assert len(aulas) == 1
    assert aulas[0]["aula_id"] == aula_id and aulas[0]["nome"] == "Zumba avançada"
    assert aulas[0]["dia_semana"] == DOMINGO and aulas[0]["hora_fim"] == "10:30" and aulas[0]["capacidade"] == 25


def test_arquivar_aula_tira_da_grade(cliente, recepcao):
    aula_id = _criar_aula(cliente, recepcao, DOMINGO)
    assert cliente.patch(f"/aulas/{aula_id}", json={"ativo": False}, headers=recepcao).status_code == 200
    assert _semana(cliente, recepcao)["aulas"] == []


def test_aluno_reserva_aula_de_domingo(cliente, conta, db, plano_id, recepcao):
    aula_id = _criar_aula(cliente, recepcao, DOMINGO)
    domingo = segunda(hoje()) + timedelta(days=6)
    auth = _aluno_com_plano(conta, db, plano_id)
    r = cliente.post(f"/meu/aulas/{aula_id}/reservar", json={"data": str(domingo)}, headers=auth)
    assert r.status_code == 201, r.text


# ---------------------------------------------------------------- Dashboard e Relatórios

def test_dashboard_mostra_aulas_reservas_e_ocupacao_de_hoje(cliente, conta, db, plano_id, recepcao):
    hoje_ = hoje()
    aula_id = _criar_aula(cliente, recepcao, hoje_.weekday(), capacidade=4)
    _criar_aula(cliente, recepcao, hoje_.weekday(), capacidade=6, nome="Pilates")
    _criar_aula(cliente, recepcao, (hoje_.weekday() + 1) % 7, capacidade=50, nome="Outro dia")
    for _ in range(2):
        auth = _aluno_com_plano(conta, db, plano_id)
        assert cliente.post(f"/meu/aulas/{aula_id}/reservar", json={"data": str(hoje_)}, headers=auth).status_code == 201
    d = cliente.get("/dashboard", headers=recepcao).json()
    assert (d["aulas_hoje"], d["reservas_aulas_hoje"], d["ocupacao_aulas_hoje_pct"]) == (2, 2, 20)  # 2 de 10 vagas


def test_dashboard_sem_aulas_hoje(cliente, recepcao):
    d = cliente.get("/dashboard", headers=recepcao).json()
    assert (d["aulas_hoje"], d["reservas_aulas_hoje"], d["ocupacao_aulas_hoje_pct"]) == (0, 0, 0)


def test_relatorio_traz_reservas_presencas_e_aulas_mais_procuradas(cliente, conta, db, plano_id, recepcao, admin):
    hoje_ = hoje()
    aula_id = _criar_aula(cliente, recepcao, hoje_.weekday(), nome="Spinning")
    reservas = []
    for _ in range(2):
        auth = _aluno_com_plano(conta, db, plano_id)
        r = cliente.post(f"/meu/aulas/{aula_id}/reservar", json={"data": str(hoje_)}, headers=auth)
        reservas.append(r.json()["reserva_id"])
    cliente.patch(f"/reservas/{reservas[0]}", json={"presente": True}, headers=recepcao)

    aulas = cliente.get("/relatorios", headers=admin).json()["aulas"]
    mes = hoje_.strftime("%Y-%m")
    assert aulas["por_mes"][-1] == {"mes": mes, "reservas": 2, "presencas": 1}
    assert aulas["mais_procuradas"] == [{"aula": "Spinning", "reservas": 2, "presencas": 1, "presenca_pct": 50}]


def test_relatorio_nao_conta_reserva_de_aula_que_ainda_vai_acontecer(cliente, conta, db, plano_id, recepcao, admin):
    amanha = hoje() + timedelta(days=1)
    aula_id = _criar_aula(cliente, recepcao, amanha.weekday())
    auth = _aluno_com_plano(conta, db, plano_id)
    assert cliente.post(f"/meu/aulas/{aula_id}/reservar", json={"data": str(amanha)}, headers=auth).status_code == 201
    aulas = cliente.get("/relatorios", headers=admin).json()["aulas"]
    assert all(m["reservas"] == 0 for m in aulas["por_mes"]) and aulas["mais_procuradas"] == []
