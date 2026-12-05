"""IA de previsão de evasão e benchmark CPU x GPU (RF12). Até a Sprint 09 eram conferidos à mão.

O modelo é treinado uma vez para o arquivo inteiro, numa pasta temporária (não toca no modelo do servidor).
Os testes não cobram números exatos de uma rede treinada: conferem o formato, a faixa e o sentido do risco
(quem sumiu e está devendo tem mais risco do que quem treina e paga em dia).
"""
import numpy as np
import pytest
import torch

from app.ai import churn
from app.routers import dashboard

# [frequência 30d, frequência 30-60d, dias sem treinar, atrasos, meses de casa, valor mensal]
ASSIDUO = [12, 12, 1, 0, 12, 120]
SUMIDO = [0, 12, 30, 0, 12, 120]


@pytest.fixture(scope="module")
def modelo(tmp_path_factory):
    caminho = tmp_path_factory.mktemp("ia") / "evasao.pt"
    original = churn.MODEL_PATH
    churn.MODEL_PATH = str(caminho)
    churn.carregar_modelo.cache_clear()
    try:
        yield churn.treinar(epocas=10).eval()
    finally:
        churn.MODEL_PATH = original
        churn.carregar_modelo.cache_clear()


@pytest.fixture
def prever(modelo, monkeypatch):
    monkeypatch.setattr(churn, "carregar_modelo", lambda: modelo)
    return churn.prever


# ---------------------------------------------------------------- dados de treino

def test_dataset_e_reprodutivel():
    X1, y1 = churn.gerar_dataset(500, seed=1)
    X2, y2 = churn.gerar_dataset(500, seed=1)
    assert np.array_equal(X1, X2) and np.array_equal(y1, y2)


def test_dataset_tem_seis_entradas_na_escala_de_0_a_1():
    X, y = churn.gerar_dataset(2000)
    assert X.shape == (2000, 6) and y.shape == (2000,)
    assert X.min() >= 0 and X.max() <= 1
    assert set(np.unique(y)) == {0.0, 1.0}  # as duas classes aparecem


# ---------------------------------------------------------------- treino e previsão

def test_treino_salva_o_modelo_e_o_servidor_reaproveita(modelo):
    churn.carregar_modelo.cache_clear()
    carregado = churn.carregar_modelo()  # lê o arquivo salvo, não treina de novo
    x = torch.tensor(np.array([ASSIDUO], dtype=np.float32) / churn.ESCALA).to(churn.dispositivo())
    with torch.no_grad():
        assert torch.allclose(carregado(x), modelo(x))


def test_modelo_acerta_bem_mais_que_o_acaso(modelo):
    X, y = churn.gerar_dataset(4000, seed=7)  # dados que a rede não viu
    with torch.no_grad():
        previsto = (torch.sigmoid(modelo(torch.tensor(X).to(churn.dispositivo()))) > 0.5).float().cpu().numpy()
    assert (previsto == y).mean() > 0.70


def test_previsao_devolve_uma_probabilidade_por_aluno(prever):
    probs = prever([ASSIDUO, SUMIDO, [0, 0, 0, 0, 1, 80]])
    assert len(probs) == 3 and all(0 <= p <= 1 for p in probs)


def test_quem_parou_de_treinar_tem_mais_risco(prever):
    assiduo, sumido = prever([ASSIDUO, SUMIDO])
    assert sumido > assiduo + 0.3


def test_atraso_no_pagamento_aumenta_o_risco(prever):
    em_dia, devendo = prever([ASSIDUO, ASSIDUO[:3] + [4] + ASSIDUO[4:]])
    assert devendo > em_dia


def test_relatorio_calcula_o_risco_dos_alunos_e_o_dashboard_mostra(cliente, conta, prever):
    _, admin = conta("administrador")
    _, recepcao = conta("recepcao")
    cliente.post("/planos", json={"nome": "Mensal", "valor": 120, "duracao_dias": 30}, headers=admin)
    plano_id = cliente.get("/planos", headers=admin).json()[0]["id"]
    assert cliente.post("/alunos", json={"nome": "Davi Rocha", "plano_id": plano_id},
                        headers=recepcao).status_code == 201

    r = cliente.post("/relatorios/evasao", headers=admin)
    assert r.status_code == 200 and r.json()["alunos"] == 1
    risco = cliente.get("/dashboard", headers=admin).json()["alunos_em_risco"]
    assert [a["nome"] for a in risco] == ["Davi Rocha"] and 0 <= risco[0]["probabilidade"] <= 100


def test_so_o_administrador_calcula_o_risco(cliente, conta):
    _, recepcao = conta("recepcao")
    assert cliente.post("/relatorios/evasao", headers=recepcao).status_code == 403


# ---------------------------------------------------------------- benchmark CPU x GPU

def test_benchmark_mede_a_cpu_e_a_gpu_quando_existe():
    tempos = churn.benchmark.__wrapped__(lote=2000)  # sem o cache: lote pequeno, rápido
    assert tempos["cpu"] > 0
    assert ("cuda" in tempos) == torch.cuda.is_available()


def test_benchmark_desligado_responde_404(cliente, conta):
    _, admin = conta("administrador")
    assert cliente.get("/dashboard/benchmark", headers=admin).status_code == 404


def test_benchmark_ligado_e_so_para_admin_e_instrutor(cliente, conta, monkeypatch):
    monkeypatch.setattr(dashboard, "BENCHMARK_ATIVO", True)
    monkeypatch.setattr(churn, "benchmark", lambda: {"cpu": 0.01})
    assert cliente.get("/dashboard/benchmark", headers=conta("instrutor")[1]).json() == {"cpu": 0.01}
    assert cliente.get("/dashboard/benchmark", headers=conta("recepcao")[1]).status_code == 403
