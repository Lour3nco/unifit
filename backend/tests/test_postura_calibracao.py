"""Etapa 3 da análise de postura: avaliação do instrutor por repetição e calibração das regras."""
import pytest

from app.ai import postura_calibracao as cal
from app.reflexao import tabela
from conftest import aluno_id_de

AGACHAMENTO = "agachamento / afundo"


def _avaliada(fundo, correta, problema=None, sistema_apontou=False, movimento=AGACHAMENTO, topo=170, tronco=20):
    return cal.RepeticaoAvaliada(movimento, {"fundo": fundo, "topo": topo, "tronco_max": tronco},
                                 correta, problema, sistema_apontou)


# ---------------------------------------------------------------- cálculo (sem banco)

def test_melhor_limite_separa_rasas_de_corretas():
    rasas, corretas = [118, 122, 125, 130, 140], [80, 85, 88, 92, 95, 98]
    limite, acerto = cal.melhor_limite(rasas, corretas, erro_acima=True)
    assert 98 < limite < 118 and acerto == 1.0


def test_limite_de_extensao_e_erro_abaixo():
    incompletas, completas = [140, 145, 150], [165, 170, 172]
    limite, acerto = cal.melhor_limite(incompletas, completas, erro_acima=False)
    assert 150 < limite < 165 and acerto == 1.0


def test_acerto_balanceado_nao_premia_quem_nunca_acusa():
    """Com 9 corretas e 1 errada, nunca acusar acertaria 90% das vezes; o acerto balanceado dá 50%."""
    assert cal.acerto_balanceado(999, [130], [90] * 9, erro_acima=True) == 0.5


def test_relatorio_mostra_limite_atual_e_sugerido():
    """Os instrutores consideram rasa a partir de ~110°; a regra atual (100°) acusa demais."""
    avaliadas = ([_avaliada(f, False, "amplitude curta", True) for f in (112, 115, 120, 125, 130)]
                 + [_avaliada(f, True, sistema_apontou=f > 100) for f in (85, 90, 95, 102, 105, 108)])
    rel = cal.relatorio(avaliadas)
    linha = next(l for l in rel["criterios"] if l["criterio"] == "amplitude curta")
    assert (linha["com_erro"], linha["corretas"], linha["limite_atual"]) == (5, 6, 100)
    assert linha["acerto_atual"] < linha["acerto_sugerido"] == 1.0
    assert 108 < linha["limite_sugerido"] < 112
    assert rel["concordancia"] == round(8 / 11, 3)  # o sistema errou nas 3 corretas entre 100° e 110°


def test_poucos_dados_nao_geram_sugestao():
    rel = cal.relatorio([_avaliada(130, False, "amplitude curta"), _avaliada(90, True)])
    linha = next(l for l in rel["criterios"] if l["criterio"] == "amplitude curta")
    assert linha["limite_sugerido"] is None and linha["acerto_atual"] is not None


def test_relatorio_vazio():
    assert cal.relatorio([]) == {"repeticoes_avaliadas": 0, "concordancia": None,
                                 "min_por_grupo": cal.MIN_POR_GRUPO, "criterios": []}


# ---------------------------------------------------------------- API (avaliação do instrutor)

@pytest.fixture
def analise(conta, db):
    """Análise concluída de agachamento com 3 repetições (a 2ª rasa, apontada pelo sistema)."""
    aluno, _ = conta("aluno")
    ex, sp = tabela("exercicios"), tabela("sessoes_postura")
    ex_id = db.execute(ex.insert().values(nome="Agachamento livre").returning(ex.c.id)).scalar_one()
    detalhes = [{"numero": 1, "fundo": 88.0, "topo": 170.0, "tronco_max": 20.0, "problemas": []},
                {"numero": 2, "fundo": 125.0, "topo": 168.0, "tronco_max": 22.0, "problemas": ["amplitude curta: ..."]},
                {"numero": 3, "fundo": 90.0, "topo": 171.0, "tronco_max": 21.0, "problemas": []}]
    sid = db.execute(sp.insert().values(
        aluno_id=aluno_id_de(db, aluno), exercicio_id=ex_id, video_nome="v.mp4", status="concluida",
        resultado={"movimento": AGACHAMENTO, "repeticoes_detalhe": detalhes, "alertas": []}).returning(sp.c.id)).scalar_one()
    db.commit()
    return sid


def _avaliacao(*itens):
    return {"repeticoes": [{"repeticao": n, "correta": c, "problema": p} for n, c, p in itens]}


def test_instrutor_avalia_e_a_avaliacao_aparece_na_analise(cliente, conta, analise):
    instrutor, auth = conta("instrutor")
    r = cliente.put(f"/postura/{analise}/avaliacao", headers=auth,
                    json=_avaliacao((1, True, None), (2, False, "amplitude curta"), (3, True, None)))
    assert r.status_code == 200, r.text
    detalhe = cliente.get(f"/postura/{analise}", headers=auth).json()
    assert [(a["repeticao"], a["correta"], a["problema"]) for a in detalhe["avaliacao"]] == [
        (1, True, None), (2, False, "amplitude curta"), (3, True, None)]
    assert detalhe["avaliacao"][0]["avaliado_por"] == instrutor.nome


def test_nova_avaliacao_substitui_a_anterior(cliente, conta, analise):
    _, auth = conta("administrador")
    cliente.put(f"/postura/{analise}/avaliacao", headers=auth, json=_avaliacao((2, False, "amplitude curta")))
    cliente.put(f"/postura/{analise}/avaliacao", headers=auth, json=_avaliacao((2, True, None)))
    assert [a["correta"] for a in cliente.get(f"/postura/{analise}", headers=auth).json()["avaliacao"]] == [True]


@pytest.mark.parametrize("corpo,esperado", [
    (_avaliacao((9, True, None)), 422),                              # repetição que não existe
    (_avaliacao((1, True, None), (1, True, None)), 422),             # repetida
    (_avaliacao((1, True, "amplitude curta")), 422),                 # correta com problema
    (_avaliacao((1, False, None)), 422),                             # errada sem dizer o problema
    (_avaliacao((1, False, "joelho torto")), 422),                   # problema fora da lista
])
def test_avaliacao_invalida_e_recusada(cliente, conta, analise, corpo, esperado):
    _, auth = conta("instrutor")
    assert cliente.put(f"/postura/{analise}/avaliacao", headers=auth, json=corpo).status_code == esperado


def test_analise_sem_repeticoes_nao_e_avaliada(cliente, conta, db, analise):
    sp = tabela("sessoes_postura")
    db.execute(sp.update().where(sp.c.id == analise).values(resultado={"repeticoes_detalhe": []}))
    db.commit()
    _, auth = conta("instrutor")
    assert cliente.put(f"/postura/{analise}/avaliacao", headers=auth, json=_avaliacao()).status_code == 409


@pytest.mark.parametrize("perfil", ["recepcao", "aluno"])
def test_so_instrutor_e_admin_avaliam(cliente, conta, analise, perfil):
    _, auth = conta(perfil)
    r = cliente.put(f"/postura/{analise}/avaliacao", headers=auth, json=_avaliacao((1, True, None)))
    assert r.status_code == 403


def test_relatorio_de_calibracao_usa_as_avaliacoes(cliente, conta, analise):
    _, auth = conta("instrutor")
    cliente.put(f"/postura/{analise}/avaliacao", headers=auth,
                json=_avaliacao((1, True, None), (2, False, "amplitude curta"), (3, True, None)))
    rel = cliente.get("/postura/calibracao", headers=auth).json()
    assert rel["repeticoes_avaliadas"] == 3 and rel["concordancia"] == 1.0  # o sistema acertou as três
    linha = next(l for l in rel["criterios"] if l["criterio"] == "amplitude curta")
    assert (linha["com_erro"], linha["corretas"], linha["limite_sugerido"]) == (1, 2, None)  # poucos dados ainda
    assert "outro" in rel["problemas_possiveis"]
