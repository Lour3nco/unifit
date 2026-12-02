"""Baixa os vídeos públicos de referência da análise de postura:  python baixar_videos_referencia.py

Lê tests/videos_referencia/manifesto.json e baixa os que têm "url" e ainda não estão na pasta. Os vídeos da
academia (sem url) são copiados à mão para a mesma pasta. Depois: python -m pytest tests/test_postura_videos.py
"""
import json
import urllib.request
from pathlib import Path

PASTA = Path(__file__).parent / "tests" / "videos_referencia"


def main() -> None:
    manifesto = json.loads((PASTA / "manifesto.json").read_text(encoding="utf-8"))
    for video in manifesto["videos"]:
        destino = PASTA / video["arquivo"]
        if destino.exists() or not video.get("url"):
            print(f"{'já existe' if destino.exists() else 'sem url (copie à mão)'}: {video['arquivo']}")
            continue
        pedido = urllib.request.Request(video["url"], headers={"User-Agent": "UniFit-videos-referencia/1.0"})
        with urllib.request.urlopen(pedido, timeout=120) as resposta:
            destino.write_bytes(resposta.read())
        print(f"baixado: {video['arquivo']} ({destino.stat().st_size // 1024} KB) · licença: {video.get('licenca')}")


if __name__ == "__main__":
    main()
