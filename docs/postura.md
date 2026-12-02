# Análise de postura

## Etapa 1: correções sem trocar o modelo

O modelo continua o Keypoint R-CNN do torchvision. O código foi dividido em duas partes:
- `backend/app/ai/postura.py`: vídeo, modelo e detecção;
- `backend/app/ai/postura_regras.py`: regras por exercício, repetições e diagnóstico. Não usa torch, então é
  testado com séries sintéticas e dados medidos em vídeos reais em `tests/test_postura_regras.py`.

## O que mudou

| # | Problema da versão anterior | Correção |
|---|---|---|
| 1 | Pontos do esqueleto sem confiança entravam no cálculo (`MIN_PONTO = 0.0`). Filmando de lado, o lado de lá fica escondido e o modelo chuta a posição: ângulos errados e **falsas assimetrias** | Corte em 2 (`MIN_PONTO`), o mesmo do Detectron, de onde vem o modelo. O score é o valor bruto do mapa de calor, não uma probabilidade. A inclinação do tronco agora sai com um lado só visível |
| 2 | Exercício identificado por palavra solta: "mesa **flex**ora" caía em cotovelo; **stiff/terra** eram avaliados pelo joelho e levavam falso alerta de "tronco inclinado"; o quadril nunca era escolhido | **Tabela de regras por exercício** (`REGRAS`): articulação, ângulo esperado no fundo, extensão no topo e inclinação máxima do tronco (ou "não avalia", quando a inclinação faz parte do movimento). Exercício fora da tabela: avaliação genérica, sem limites de amplitude, e o resultado avisa |
| 3 | Só 60 quadros por vídeo (vídeo de 30 s → 2 quadros/s): o fundo de repetições rápidas não era amostrado | 10 quadros/s e até 120 quadros (`POSTURA_MAX_QUADROS`). Vídeo longo demais gera um aviso |
| 4 | Cada quadro usava a pessoa de maior confiança: podia **pular para outra pessoa** da academia | Segue a mesma pessoa pela sobreposição com o quadro anterior. No primeiro quadro, escolhe a maior (mais perto da câmera) |
| 5 | Vídeo filmado de frente gerava diagnóstico errado (em 2D, o joelho parece sempre esticado) | Detecta pela proporção ombros/tronco, avisa para gravar de lado e **não julga a execução** |
| 6 | O "o que está errado" era uma lista genérica | **Diagnóstico por repetição**: momento no vídeo, ângulo no fundo e no topo, e o que ficou fora do esperado, com imagem do esqueleto (até 3 repetições com problema). O resumo diz em quais repetições ocorreu |
| 7 | **Repetição rasa sumia da contagem**: o limiar dependia da amplitude total do vídeo, e uma repetição até 130° entre outras até 85° não era contada (achado pelos testes novos) | Contagem por pontos de virada: toda descida e volta de pelo menos 25° é uma repetição, medida sozinha. Funciona também para quem começa flexionado (cadeira extensora) |
| — | Orientação de gravação era uma linha de dica | A tela de envio mostra como gravar (de lado, câmera parada, corpo inteiro, só o aluno, 10 a 30 s) |

## Regras por exercício (primeira versão)

Ângulo da articulação: 180° = estendida. "Fundo máx." = no ponto mais flexionado, chegar a esse valor ou menos.

| Movimento | Palavras no nome/grupo | Articulação | Fundo máx. | Topo mín. | Tronco máx. |
|---|---|---|---|---|---|
| Mesa/cadeira flexora | flexora | joelho | 80° | 150° | não avalia |
| Cadeira extensora | extensora | joelho | 100° | 160° | não avalia |
| Stiff / levantamento terra | stiff, terra, romeno, good morning | quadril | 110° | 160° | não avalia |
| Elevação pélvica | elevação pélvica, hip thrust, ponte | quadril | — | 160° | não avalia |
| Leg press / hack | leg press, leg 45, hack | joelho | 100° | 155° | não avalia |
| Agachamento / afundo | agach, afundo, avanço, passada, búlgaro, squat | joelho | 100° | 160° | 50° |
| Rosca (bíceps) | rosca, bíceps | cotovelo | 70° | 150° | 20° (sem balanço) |
| Empurrar | supino, flexão, paralela, mergulho, desenvolvimento, tríceps, push | cotovelo | 100° | 155° | não avalia |
| Puxar | remada, puxada, pulldown, barra fixa, pull | cotovelo | 100° | 150° | não avalia |

**Esses limites são uma primeira versão e precisam ser calibrados com vídeos reais.** O cadastro do exercício
importa: é pelo nome e pelo grupo muscular que a regra é escolhida.

## Limitações que continuam
- Análise em 2D: depende de o vídeo ser gravado de lado.
- Joelho para dentro (valgo) e pés/tornozelos não são avaliados: precisam de vídeo de frente e de um modelo com
  mais pontos (etapa 2).
- Em CPU, cada quadro leva cerca de 0,5 s: 120 quadros são cerca de 1 minuto por vídeo.

## Etapa 2: troca do modelo (MediaPipe) e validação com vídeos reais

### Modelo
- **Padrão: MediaPipe Pose Landmarker** (`full`, licença Apache 2.0), em `backend/app/ai/postura_modelos.py`.
  - Dá a visibilidade de cada ponto de 0 a 1: ponto abaixo de 0,5 não entra no cálculo.
  - Estima os pontos em **3D**: os ângulos de joelho, quadril e cotovelo dependem bem menos de onde a câmera está.
  - No modo vídeo, segue a mesma pessoa de um quadro para o outro.
  - O arquivo do modelo (~9 MB) é baixado do repositório oficial do MediaPipe na primeira análise, para
    `POSTURA_MODELOS_DIR` (padrão `~/.cache/unifit`). No Docker ele é baixado durante o build.
- **Alternativa: Keypoint R-CNN** com `POSTURA_MODELO=rcnn`. É o modelo anterior: só 2D e mais lento, mas usa a
  GPU (CUDA) quando houver (RNF07).
- As regras recebem uma `Deteccao` neutra (pontos, visibilidade e, quando houver, pontos 3D): trocar o modelo não
  muda nenhuma regra.

| | MediaPipe | Keypoint R-CNN |
|---|---|---|
| Vídeo de 7 s (CPU) | 107 quadros em **2,7 s** | 71 quadros em 87 s |
| Quadros por segundo de vídeo | até 15 (até 450 por vídeo) | até 10 (até 120 por vídeo) |
| Ângulos | 3D | 2D |

### Validação com vídeos reais
Dois vídeos de agachamento do Wikimedia Commons, só para teste local (não estão no repositório):
- [Squat - exercise demonstration video](https://commons.wikimedia.org/wiki/File:Squat_-_exercise_demonstration_video.webm), CC BY 3.0;
- [Kettlebell Racked Squats (side view)](https://commons.wikimedia.org/wiki/File:Kettlebell_Racked_Squats_(side_view).webm), da categoria
  [Kettlebell exercises](https://commons.wikimedia.org/wiki/Category:Kettlebell_exercises).

Cada problema encontrado virou correção e teste em `tests/test_postura_regras.py`, com os dados medidos:

| Vídeo | Primeiro resultado | Causa | Correção | Resultado final |
|---|---|---|---|---|
| Demonstração (de costas, na diagonal, pés fora do quadro) | Barrado como "rastreamento instável" | O critério contava inversões de direção; a 15 quadros/s, cada tremida de 1° contava. O ruído real era de 0,5° | Instabilidade medida pelo ruído (série crua x suavizada): instável acima de 5° de média | Rastreamento estável |
| Demonstração | Falsa "diferença de 50° entre os lados" | Pés fora do quadro e um lado escondido: o modelo estima a posição da parte que não vê | Corpo cortado é detectado e a execução não é julgada. Esquerdo x direito só é comparado de frente/costas | Só o aviso "parte do corpo fora do quadro" |
| De lado (contraluz) | 8 "repetições", a 1ª e a última com "amplitude curta" | São a pessoa se curvando para pegar e soltar os kettlebells | Início/fim bem mais raso (+40°) **e** com tronco bem mais curvado (+25°) é preparação e não conta. Uma última repetição rasa por cansaço continua contada | **6 agachamentos, todos corretos** (fundo de 32° a 57°), mais o aviso dos 2 movimentos de preparação |

### Dependências
- `mediapipe` exige o `opencv-contrib-python`, que substitui o `opencv-python-headless`. Os dois instalam o
  mesmo módulo `cv2` e não podem ficar juntos.
- O Dockerfile instala `libgl1` e `libglib2.0-0`, exigidas por esse OpenCV.
- **No ambiente que roda o backend:** `pip uninstall -y opencv-python-headless` e depois
  `pip install -r requirements.txt`.

## Etapa 3: calibração com a avaliação dos instrutores

Calibrar exige saber a resposta certa de cada repetição. Em vez de depender de um lote de vídeos montado uma vez,
a resposta vem do uso: o instrutor avalia as repetições das análises, e essas avaliações viram a base de referência
da academia.

### Como funciona
1. **Avaliação do instrutor.** Na análise, a tabela "Repetição por repetição" tem a coluna **Sua avaliação**:
   correta, amplitude curta, extensão incompleta, tronco inclinado ou outro erro. Salvar substitui a avaliação
   anterior daquela análise (migração `014_avaliacao_postura.sql`, tabela `postura_avaliacoes`).
2. **Relatório de calibração.** O quadro **Calibração das regras**, na mesma tela, o `GET /postura/calibracao` e
   o comando `python calibrar_postura.py` mostram:
   - a **concordância** entre o sistema e os instrutores;
   - por movimento e critério, o **limite atual** e o **limite sugerido**, com o acerto de cada um.
   O limite sugerido é o que melhor separa as repetições que os instrutores apontaram com aquele erro das que
   marcaram como corretas. Usa o acerto **balanceado**, porque costuma haver muito mais repetições corretas que
   erradas. Só há sugestão com pelo menos 5 repetições em cada grupo.
3. **Ajuste.** A sugestão não muda nada sozinha. A equipe ajusta `REGRAS` em `postura_regras.py` e roda os testes.
   O resultado guardado de cada análise já tem os ângulos de cada repetição, então os vídeos não precisam ser
   guardados.

### Vídeos de referência (teste de ponta a ponta)
- `backend/tests/videos_referencia/manifesto.json` lista cada vídeo e o resultado esperado: número de
  repetições, quais devem ser apontadas, corpo cortado etc.
- `tests/test_postura_videos.py` roda o modelo de verdade em cada vídeo e compara. Vídeo ausente: o teste é pulado.
- Os vídeos públicos (os dois do Wikimedia) são baixados com `python baixar_videos_referencia.py`. Os da academia
  são copiados para a pasta e descritos no manifesto. Os vídeos ficam fora do repositório (`.gitignore`); só o
  manifesto é versionado.

### Rotina recomendada
- **No dia a dia:** o instrutor avalia as repetições das análises que fizer.
- **Uma vez por mês, ou a cada ~50 repetições avaliadas:** abrir a calibração e, onde o limite sugerido tiver acerto
  claramente maior que o atual, ajustar a regra.
- **Para cada exercício importante:** guardar 2 ou 3 vídeos de referência (um correto e um com erro conhecido) no
  manifesto, para garantir que um ajuste não piore outro caso.

### Testes
`tests/test_postura_calibracao.py`: cálculo do limite, acerto balanceado, relatório e a API de avaliação
(permissões e validação).
