"""Análise de postura (RF de visão computacional): lê o vídeo, detecta o esqueleto e aplica as regras.

O modelo de pose fica em postura_modelos.py (MediaPipe por padrão; Keypoint R-CNN com POSTURA_MODELO=rcnn) e as
regras (ângulos, repetições e o que está errado em cada uma) em postura_regras.py. É apoio ao instrutor, não
diagnóstico.
"""
import base64
import time

import cv2

from . import postura_regras as regras
from .postura_modelos import detector

MAX_IMAGENS_REPETICOES = 3  # quadros das repetições com problema guardados no resultado (cada um ~30 KB)
ESQUELETO = [(5, 7), (7, 9), (6, 8), (8, 10), (5, 6), (5, 11), (6, 12), (11, 12),
             (11, 13), (13, 15), (12, 14), (14, 16)]


def _ler_quadros(caminho: str, fps_alvo: int, max_quadros: int):
    cap = cv2.VideoCapture(caminho)
    if not cap.isOpened():
        raise ValueError("Não foi possível abrir o vídeo. Use MP4, MOV, AVI ou WEBM.")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    passo = max(1, round(fps / fps_alvo))
    if total:
        passo = max(passo, -(-total // max_quadros))  # divisão arredondada para cima
    quadros, tempos, i = [], [], 0
    while len(quadros) < max_quadros and cap.grab():
        if i % passo == 0:
            ok, img = cap.retrieve()
            if ok:
                escala = 960 / max(img.shape[:2])
                if escala < 1:  # vídeos grandes: reduz antes, economiza memória e tempo
                    img = cv2.resize(img, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA)
                quadros.append(img)
                tempos.append(i / fps)
        i += 1
    cap.release()
    if not quadros:
        raise ValueError("O vídeo não tem quadros legíveis.")
    duracao = (total or i) / fps
    return quadros, tempos, fps, duracao


def _imagem(quadro, deteccao: regras.Deteccao | None, rotulo: str) -> str | None:
    """Quadro com o esqueleto desenhado (só os pontos visíveis), em JPEG base64 (vai para o histórico)."""
    if deteccao is None:
        return None
    img = quadro.copy()
    pontos, visivel = deteccao.pontos, deteccao.visiveis
    for a, b in ESQUELETO:
        if visivel[a] and visivel[b]:
            cv2.line(img, tuple(map(int, pontos[a])), tuple(map(int, pontos[b])), (255, 155, 127), 3, cv2.LINE_AA)
    for i in range(5, 17):
        if visivel[i]:
            cv2.circle(img, tuple(map(int, pontos[i])), 5, (247, 236, 232), -1, cv2.LINE_AA)
    cv2.putText(img, rotulo, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (99, 122, 255), 2, cv2.LINE_AA)
    escala = 480 / max(img.shape[:2])
    if escala < 1:
        img = cv2.resize(img, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 72])
    return "data:image/jpeg;base64," + base64.b64encode(buf).decode() if ok else None


def _resumos(medidas: list) -> dict:
    """Mínimo, máximo, amplitude e cobertura de cada medida, a partir das séries suavizadas."""
    resumo = {n: r for n in list(regras.ANGULOS) + ["tronco"]
              if (r := regras.resumo_da_serie(regras.suavizar([m.get(n) for m in medidas])))}
    for art in regras.ARTICULACOES:
        if r := regras.resumo_da_serie(regras.suavizar([regras.media_lados(m, art) for m in medidas])):
            resumo[art] = r
    return resumo


def analisar(caminho: str, exercicio: str, grupo: str | None) -> dict:
    modelo = detector()
    quadros, tempos, fps, duracao = _ler_quadros(caminho, modelo.fps_alvo, modelo.max_quadros)
    inicio = time.perf_counter()
    deteccoes = modelo.detectar(quadros, tempos)
    tempo_ia = time.perf_counter() - inicio

    medidas = [regras.medidas(d) for d in deteccoes]
    resumo = _resumos(medidas)
    regra = regras.regra_para(exercicio, grupo, resumo)
    art = regra.articulacao
    bruto = [regras.media_lados(m, art) for m in medidas]
    sinal = regras.suavizar(bruto)
    tronco = regras.suavizar([m.get("tronco") for m in medidas])
    repeticoes, preparacao = regras.separar_preparacao(regras.segmentar_repeticoes(sinal), tronco)
    detalhes = regras.detalhar_repeticoes(repeticoes, regra, tronco, tempos)

    altura, largura = quadros[0].shape[:2]
    condicoes = regras.CondicoesDoVideo(
        pct_pessoa=sum(d is not None for d in deteccoes) / len(deteccoes),
        fps_efetivo=len(quadros) / duracao if duracao else float(modelo.fps_alvo),
        angulos_3d=modelo.angulos_3d,
        instavel=regras.rastreamento_instavel(bruto, sinal),
        de_frente=regras.filmado_de_frente(deteccoes),
        corpo_cortado=regras.membros_fora_do_quadro(deteccoes, art, largura, altura))

    for d in [d for d in detalhes if d["problemas"]][:MAX_IMAGENS_REPETICOES]:
        d["imagem"] = _imagem(quadros[d["quadro"]], deteccoes[d["quadro"]], f"{d['numero']}a rep: {art} {d['fundo']:.0f} graus")
    validos = [i for i, v in enumerate(sinal) if v is not None]
    pior = min(validos, key=lambda i: sinal[i]) if validos else None

    return {
        "fps_original": round(fps, 2),
        "fps_processado": round(len(quadros) / tempo_ia, 2) if tempo_ia else None,
        "duracao_seg": round(duracao, 2),
        "resultado": {
            "dispositivo": modelo.dispositivo,
            "modelo": modelo.nome,
            "angulos_3d": modelo.angulos_3d,
            "quadros_analisados": len(quadros),
            "quadros_por_segundo": round(condicoes.fps_efetivo, 1),
            "quadros_com_pessoa": sum(d is not None for d in deteccoes),
            "tempo_ia_seg": round(tempo_ia, 2),
            "movimento": regra.movimento,
            "regra": {"fundo_max": regra.fundo_max, "topo_min": regra.topo_min, "tronco_max": regra.tronco_max},
            "articulacao_principal": art,
            "repeticoes": len(repeticoes),
            "repeticoes_detalhe": detalhes if condicoes.execucao_avaliavel else [],
            "rastreamento_estavel": not condicoes.instavel,
            "filmado_de_frente": condicoes.de_frente,
            "corpo_cortado": condicoes.corpo_cortado,
            "resumo": resumo,
            "serie": [{"t": round(t, 2), **{a: regras.media_lados(m, a) for a in regras.ARTICULACOES},
                       "tronco": m.get("tronco")} for t, m in zip(tempos, medidas)],
            "movimentos_preparacao": [round(tempos[x.fundo_i], 2) for x in preparacao],
            "alertas": regras.alertas(regra, resumo, detalhes, repeticoes, condicoes, preparacao),
            "imagem": (_imagem(quadros[pior], deteccoes[pior], f"{art} {sinal[pior]:.0f} graus")
                       if pior is not None else None),
        },
    }
