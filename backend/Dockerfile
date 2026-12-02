FROM python:3.11-slim
WORKDIR /code
# bibliotecas de sistema do OpenCV (opencv-contrib-python, exigido pelo MediaPipe)
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0     && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# modelo de pose do MediaPipe (~9 MB) baixado no build: o contêiner não depende de internet para a 1ª análise
ENV POSTURA_MODELOS_DIR=/code/modelos
RUN mkdir -p /code/modelos && python -c "import urllib.request; urllib.request.urlretrieve('https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task', '/code/modelos/pose_landmarker_full.task')"
COPY app ./app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
