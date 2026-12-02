"""Análise de postura de ponta a ponta em vídeos reais de referência (tests/videos_referencia/manifesto.json).

Roda o modelo de verdade. Vídeo ausente: o teste é pulado (baixe com 'python baixar_videos_referencia.py' ou copie
os vídeos da academia para a pasta). Cada vídeo novo da academia com o resultado esperado vira um teste: é assim
que as regras ficam calibradas sem regredir.
"""
import json
from pathlib import Path

import pytest

PASTA = Path(__file__).parent / "videos_referencia"
VIDEOS = json.loads((PASTA / "manifesto.json").read_text(encoding="utf-8"))["videos"]


@pytest.fixture(scope="module")
def analisar():
    from app.ai import postura
    return postura.analisar


@pytest.mark.parametrize("video", VIDEOS, ids=[v["arquivo"] for v in VIDEOS])
def test_video_de_referencia(analisar, video):
    caminho = PASTA / video["arquivo"]
    if not caminho.exists():
        pytest.skip(f"{video['arquivo']} não está em tests/videos_referencia (rode python baixar_videos_referencia.py)")
    r = analisar(str(caminho), video["exercicio"], None)["resultado"]
    esperado = video["esperado"]
    obtido = {
        "movimento": r["movimento"], "corpo_cortado": r["corpo_cortado"], "filmado_de_frente": r["filmado_de_frente"],
        "rastreamento_estavel": r["rastreamento_estavel"], "repeticoes": r["repeticoes"],
        "movimentos_preparacao": len(r["movimentos_preparacao"]),
        "repeticoes_com_problema": [d["numero"] for d in r["repeticoes_detalhe"] if d["problemas"]],
    }
    assert {k: obtido[k] for k in esperado} == esperado, video["descricao"]
