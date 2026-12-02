"""Modelos de pose da análise de postura. Cada detector recebe os quadros do vídeo e devolve, por quadro, a
Deteccao (17 pontos COCO) da MESMA pessoa ao longo do vídeo, ou None.

- MediaPipe Pose Landmarker (padrão, Apache 2.0): rápido em CPU (permite analisar muito mais quadros), dá a
  visibilidade de cada ponto de 0 a 1 e estima os pontos em 3D, então os ângulos dependem menos da posição da câmera.
- Keypoint R-CNN do torchvision (POSTURA_MODELO=rcnn): o modelo anterior, só em 2D, mais lento; usa a GPU (CUDA)
  quando houver (RNF07).
"""
import logging
import os
import tempfile
import urllib.request
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from .postura_regras import Deteccao, escolher_pessoa

log = logging.getLogger("unifit")

# ---------------------------------------------------------------- MediaPipe

# índice MediaPipe (33 pontos) -> índice COCO (17 pontos): nariz, olhos, orelhas, ombros, cotovelos, punhos,
# quadris, joelhos e tornozelos. "Esquerdo" é o do aluno nos dois padrões.
MEDIAPIPE_PARA_COCO = {0: 0, 2: 1, 5: 2, 7: 3, 8: 4, 11: 5, 12: 6, 13: 7, 14: 8, 15: 9, 16: 10,
                       23: 11, 24: 12, 25: 13, 26: 14, 27: 15, 28: 16}
MIN_VISIBILIDADE = 0.5  # probabilidade (0 a 1) de o ponto estar visível, e não escondido atrás do corpo
URL_MODELO_MEDIAPIPE = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/"
                        "float16/latest/pose_landmarker_full.task")


def deteccao_de_mediapipe(pontos_imagem, pontos_mundo, largura: int, altura: int) -> Deteccao:
    """Converte os 33 pontos do MediaPipe nos 17 do COCO. pontos_imagem vêm normalizados (0 a 1) e viram pixels;
    pontos_mundo vêm em metros, com origem no quadril (são os usados nos ângulos em 3D)."""
    pontos = np.zeros((17, 2))
    pontos_3d = np.zeros((17, 3))
    visiveis = np.zeros(17, dtype=bool)
    for i_mp, i_coco in MEDIAPIPE_PARA_COCO.items():
        p, w = pontos_imagem[i_mp], pontos_mundo[i_mp]
        pontos[i_coco] = (p.x * largura, p.y * altura)
        pontos_3d[i_coco] = (w.x, w.y, w.z)
        visiveis[i_coco] = (p.visibility or 0) >= MIN_VISIBILIDADE
    return Deteccao(pontos, visiveis, pontos_3d)


def _arquivo_modelo_mediapipe() -> str:
    """Arquivo do modelo (~9 MB). Na primeira vez é baixado do repositório oficial do MediaPipe para a pasta
    POSTURA_MODELOS_DIR (padrão: ~/.cache/unifit). O download vai para um arquivo temporário e só então é movido,
    para uma queda no meio não deixar um modelo pela metade."""
    pasta = Path(os.getenv("POSTURA_MODELOS_DIR", Path.home() / ".cache" / "unifit"))
    arquivo = pasta / "pose_landmarker_full.task"
    if not arquivo.exists():
        pasta.mkdir(parents=True, exist_ok=True)
        log.info("postura: baixando o modelo do MediaPipe para %s", arquivo)
        with tempfile.NamedTemporaryFile(dir=pasta, delete=False) as tmp:
            with urllib.request.urlopen(URL_MODELO_MEDIAPIPE, timeout=60) as resposta:
                tmp.write(resposta.read())
        os.replace(tmp.name, arquivo)
    return str(arquivo)


class DetectorMediaPipe:
    nome = "MediaPipe Pose Landmarker (full, 3D)"
    dispositivo = "cpu"
    angulos_3d = True
    fps_alvo = 15
    # ~30 ms por quadro em CPU: 450 quadros (30 s de vídeo a 15 quadros/s) levam uns 15 segundos
    max_quadros = int(os.getenv("POSTURA_MAX_QUADROS", "450"))

    def detectar(self, quadros: list, tempos: list) -> list:
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        opcoes = vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=_arquivo_modelo_mediapipe()),
            running_mode=vision.RunningMode.VIDEO,  # segue a mesma pessoa de um quadro para o outro
            num_poses=1, min_pose_detection_confidence=0.5, min_tracking_confidence=0.5)
        saida = []
        with vision.PoseLandmarker.create_from_options(opcoes) as detector:  # um por vídeo: o modo VIDEO guarda estado
            for quadro, t in zip(quadros, tempos):
                imagem = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(quadro, cv2.COLOR_BGR2RGB))
                r = detector.detect_for_video(imagem, int(t * 1000))
                altura, largura = quadro.shape[:2]
                saida.append(deteccao_de_mediapipe(r.pose_landmarks[0], r.pose_world_landmarks[0], largura, altura)
                             if r.pose_landmarks else None)
        return saida


# ---------------------------------------------------------------- Keypoint R-CNN (torchvision)

# Score do ponto no Keypoint R-CNN: valor bruto do mapa de calor (não é probabilidade). Abaixo de 2 o ponto costuma
# estar escondido e a posição é chutada. 2 é o corte usado pelo Detectron, de onde vem o modelo.
MIN_SCORE_RCNN = 2.0
MIN_PESSOA = 0.8  # confiança mínima da detecção de pessoa
LADO_MODELO_RCNN = 480
LOTE_RCNN = 4


class DetectorRCNN:
    nome = "Keypoint R-CNN ResNet50 FPN (COCO, 2D)"
    angulos_3d = False
    fps_alvo = 10
    # em CPU, ~0,5 s por quadro: 120 quadros levam por volta de 1 minuto
    max_quadros = int(os.getenv("POSTURA_MAX_QUADROS", "120"))

    @property
    def dispositivo(self) -> str:
        from .churn import dispositivo
        return str(dispositivo())

    @staticmethod
    @lru_cache(maxsize=1)
    def _modelo():
        """Na primeira vez o torchvision baixa os pesos (~230 MB) para o cache do torch."""
        from torchvision.models.detection import KeypointRCNN_ResNet50_FPN_Weights, keypointrcnn_resnet50_fpn

        from .churn import dispositivo
        m = keypointrcnn_resnet50_fpn(weights=KeypointRCNN_ResNet50_FPN_Weights.COCO_V1,
                                      min_size=LADO_MODELO_RCNN, max_size=LADO_MODELO_RCNN * 2)
        return m.to(dispositivo()).eval()

    def detectar(self, quadros: list, tempos: list) -> list:
        import torch

        from .churn import dispositivo
        dev, modelo = dispositivo(), self._modelo()
        saida, anterior = [], None
        with torch.no_grad():
            for k in range(0, len(quadros), LOTE_RCNN):
                lote = [torch.from_numpy(cv2.cvtColor(q, cv2.COLOR_BGR2RGB)).permute(2, 0, 1).float().div(255).to(dev)
                        for q in quadros[k:k + LOTE_RCNN]]
                for r in modelo(lote):
                    confiaveis = (r["scores"] >= MIN_PESSOA).nonzero().flatten().tolist()
                    caixas = [r["boxes"][i].tolist() for i in confiaveis]
                    escolhida = escolher_pessoa(caixas, anterior)
                    if escolhida is None:
                        saida.append(None)
                        continue
                    i, anterior = confiaveis[escolhida], caixas[escolhida]
                    saida.append(Deteccao(r["keypoints"][i, :, :2].cpu().numpy(),
                                          r["keypoints_scores"][i].cpu().numpy() > MIN_SCORE_RCNN))
        if dev.type == "cuda":
            torch.cuda.synchronize()
        return saida


@lru_cache(maxsize=1)
def detector():
    """Detector configurado em POSTURA_MODELO: "mediapipe" (padrão) ou "rcnn"."""
    escolhido = os.getenv("POSTURA_MODELO", "mediapipe").lower()
    if escolhido not in ("mediapipe", "rcnn"):
        raise ValueError(f"POSTURA_MODELO inválido: {escolhido!r} (use mediapipe ou rcnn)")
    return DetectorRCNN() if escolhido == "rcnn" else DetectorMediaPipe()
