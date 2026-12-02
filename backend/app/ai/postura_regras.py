"""Regras da análise de postura: dos pontos do corpo ao diagnóstico de cada repetição.

Não usa torch, MediaPipe nem OpenCV: recebe as detecções já feitas (postura_modelos.py), no formato neutro
Deteccao, e por isso pode ser testado com séries sintéticas de ângulos (tests/test_postura_regras.py).

Os ângulos são da articulação: 180° = estendida (reta); quanto menor, mais flexionada. A inclinação do tronco é
em relação à vertical (0° = em pé). Os limites das regras são uma primeira versão, a calibrar com vídeos de
referência (execuções corretas e com erros conhecidos). É apoio ao instrutor, não diagnóstico.
"""
import math
import unicodedata
from dataclasses import dataclass, field, replace
from statistics import median

import numpy as np

MIN_COBERTURA_LADO = 0.6   # para comparar os lados, cada um precisa estar visível em 60% dos quadros
LIMITE_DE_FRENTE = 0.55    # largura dos ombros / altura do tronco acima disso: filmado de frente, não de lado
MIN_FPS_EFETIVO = 4        # abaixo disso, o ponto mais baixo de uma repetição rápida pode não ser amostrado

# índices COCO: 5/6 ombros, 7/8 cotovelos, 9/10 punhos, 11/12 quadris, 13/14 joelhos, 15/16 tornozelos
ANGULOS = {
    "joelho_esq": (11, 13, 15), "joelho_dir": (12, 14, 16),
    "quadril_esq": (5, 11, 13), "quadril_dir": (6, 12, 14),
    "cotovelo_esq": (5, 7, 9), "cotovelo_dir": (6, 8, 10),
}
ARTICULACOES = ("joelho", "quadril", "cotovelo")
NOME_ARTICULACAO = {"joelho": "joelho", "quadril": "quadril", "cotovelo": "cotovelo"}


# ---------------------------------------------------------------- detecção (formato neutro, igual para todo modelo)

@dataclass(frozen=True)
class Deteccao:
    """Esqueleto de uma pessoa num quadro, nos 17 pontos do padrão COCO.
    pontos: 17x2 em pixels da imagem (desenho e inclinação do tronco).
    visiveis: 17 booleanos; ponto escondido (ex.: o lado do corpo longe da câmera) tem a posição chutada pelo
    modelo e não entra em nenhum cálculo. Cada modelo decide o corte da própria confiança.
    pontos_3d: 17x3 em metros, quando o modelo estima profundidade (MediaPipe): os ângulos das articulações saem
    em 3D e dependem bem menos de onde a câmera está."""
    pontos: np.ndarray
    visiveis: np.ndarray
    pontos_3d: np.ndarray | None = None


# ---------------------------------------------------------------- regras por exercício

@dataclass(frozen=True)
class Regra:
    movimento: str                 # como aparece no resultado
    palavras: tuple[str, ...]      # termos procurados no nome e no grupo do exercício (sem acento, minúsculos)
    articulacao: str               # articulação que define a repetição
    fundo_max: float | None        # no ponto mais flexionado, chegar a este ângulo ou menos (amplitude completa)
    topo_min: float | None         # no topo, estender pelo menos até este ângulo
    tronco_max: float | None       # inclinação máxima do tronco; None = não avalia (deitado, sentado, inclinado de propósito)
    especifica: bool = field(default=True, compare=False)


# Ordem importa: as mais específicas primeiro ("flexora" antes de "flexao", "leg press" antes de "agach").
REGRAS = (
    Regra("mesa/cadeira flexora", ("flexora",), "joelho", fundo_max=80, topo_min=150, tronco_max=None),
    Regra("cadeira extensora", ("extensora",), "joelho", fundo_max=100, topo_min=160, tronco_max=None),
    Regra("stiff / levantamento terra", ("stiff", "terra", "romeno", "good morning"), "quadril",
          fundo_max=110, topo_min=160, tronco_max=None),  # tronco inclinado faz parte do movimento
    Regra("elevação pélvica", ("elevacao pelvica", "hip thrust", "ponte"), "quadril",
          fundo_max=None, topo_min=160, tronco_max=None),
    Regra("leg press / hack", ("leg press", "leg 45", "hack"), "joelho", fundo_max=100, topo_min=155, tronco_max=None),
    Regra("agachamento / afundo", ("agach", "afundo", "avanco", "passada", "bulgaro", "squat"), "joelho",
          fundo_max=100, topo_min=160, tronco_max=50),
    Regra("rosca (bíceps)", ("rosca", "biceps"), "cotovelo", fundo_max=70, topo_min=150, tronco_max=20),
    Regra("empurrar (supino, flexão, tríceps)", ("supino", "flexao", "paralela", "mergulho", "desenvolvimento",
                                                 "triceps", "push"), "cotovelo",
          fundo_max=100, topo_min=155, tronco_max=None),
    Regra("puxar (remada, puxada, barra)", ("remada", "puxada", "pulldown", "barra fixa", "pull"), "cotovelo",
          fundo_max=100, topo_min=150, tronco_max=None),
)


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def regra_para(nome: str, grupo: str | None, resumo: dict) -> Regra:
    """Regra do exercício pelo nome/grupo. Sem regra conhecida: avaliação genérica na articulação que mais se
    moveu, sem limites de amplitude (só repetições, simetria e regularidade)."""
    texto = _sem_acento(f"{nome} {grupo or ''}")
    for regra in REGRAS:
        if any(p in texto for p in regra.palavras):
            return regra
    amplitudes = {a: resumo.get(a, {}).get("amplitude", 0) for a in ARTICULACOES}
    return Regra("genérico", (), max(amplitudes, key=amplitudes.get), None, None, None, especifica=False)


# ---------------------------------------------------------------- de pontos a ângulos

def _angulo(a, b, c) -> float:
    v1, v2 = a - b, c - b
    cos = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6)
    return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))


def medidas(deteccao: Deteccao | None) -> dict:
    """Ângulos de um quadro; só entram os que têm os três pontos visíveis. Em 3D quando o modelo estima."""
    if deteccao is None:
        return {}
    visiveis = deteccao.visiveis
    espaco = deteccao.pontos_3d if deteccao.pontos_3d is not None else deteccao.pontos
    m = {nome: round(_angulo(espaco[a], espaco[b], espaco[c]), 1)
         for nome, (a, b, c) in ANGULOS.items() if visiveis[a] and visiveis[b] and visiveis[c]}
    # inclinação em relação à vertical da imagem: precisa da câmera em pé, como pedem as orientações de gravação
    meio_ombros, meio_quadris = _meio(deteccao, 5, 6), _meio(deteccao, 11, 12)
    if meio_ombros is not None and meio_quadris is not None:
        v = meio_ombros - meio_quadris
        m["tronco"] = round(math.degrees(math.atan2(abs(v[0]), abs(v[1]) + 1e-6)), 1)
    return m


def _meio(deteccao: Deteccao, esq: int, dir_: int):
    """Meio entre os dois lados, ou o lado visível (filmado de lado, o outro costuma estar escondido)."""
    lados = [deteccao.pontos[i] for i in (esq, dir_) if deteccao.visiveis[i]]
    return sum(lados) / len(lados) if lados else None


def proporcao_ombros(deteccao: Deteccao | None) -> float | None:
    """Largura dos ombros / altura do tronco na imagem. De lado fica perto de 0; de frente, perto de 0,7 a 1."""
    if deteccao is None or not all(deteccao.visiveis[i] for i in (5, 6, 11, 12)):
        return None
    pontos = deteccao.pontos
    tronco = np.linalg.norm((pontos[5] + pontos[6]) / 2 - (pontos[11] + pontos[12]) / 2)
    return float(np.linalg.norm(pontos[5] - pontos[6]) / tronco) if tronco > 1 else None


def filmado_de_frente(deteccoes: list) -> bool:
    proporcoes = [p for d in deteccoes if (p := proporcao_ombros(d)) is not None]
    return len(proporcoes) >= 5 and float(np.median(proporcoes)) > LIMITE_DE_FRENTE


def media_lados(m: dict, articulacao: str):
    vals = [m[k] for k in (f"{articulacao}_esq", f"{articulacao}_dir") if k in m]
    return round(sum(vals) / len(vals), 1) if vals else None


def suavizar(serie: list, janela: int = 5) -> list:
    """Filtro de MEDIANA: remove picos de 1 a 2 quadros do rastreamento (um quadro em que o modelo troca os
    braços ou perde um ponto) sem arredondar o movimento real."""
    h = janela // 2
    saida = []
    for i, v in enumerate(serie):
        vizinhos = sorted(x for x in serie[max(0, i - h):i + h + 1] if x is not None)
        saida.append(vizinhos[len(vizinhos) // 2] if v is not None and vizinhos else None)
    return saida


def resumo_da_serie(valores: list) -> dict | None:
    vals = [v for v in valores if v is not None]
    if not vals:
        return None
    return {"min": round(min(vals), 1), "max": round(max(vals), 1), "amplitude": round(max(vals) - min(vals), 1),
            "cobertura": round(len(vals) / len(valores), 2)}


# ---------------------------------------------------------------- repetições

@dataclass(frozen=True)
class Repeticao:
    numero: int
    fundo_i: int       # índice do quadro mais flexionado
    fundo: float
    topo: float        # maior extensão depois do fundo, até a próxima descida
    inicio_i: int
    fim_i: int


MIN_MOVIMENTO = 25.0  # graus: descida/subida menor que isso é tremida ou ruído, não repetição
RUIDO_MAX = 5.0       # graus: ruído médio do rastreamento acima disso torna a análise não confiável


def _pontos_de_virada(serie: list) -> list[tuple[int, float, str]]:
    """Fundos e topos do movimento: (índice, ângulo, "fundo" | "topo"). Um extremo só é confirmado quando o ângulo
    volta pelo menos MIN_MOVIMENTO graus a partir dele. O último extremo do vídeo entra mesmo sem a volta."""
    pontos = [(i, v) for i, v in enumerate(serie) if v is not None]
    if not pontos:
        return []
    viradas = []
    (alto_i, alto), (baixo_i, baixo) = pontos[0], pontos[0]
    direcao = None  # "desce" ou "sobe", depois do primeiro movimento confirmado
    for i, v in pontos[1:]:
        if direcao != "desce" and v > alto:
            alto_i, alto = i, v
        if direcao != "sobe" and v < baixo:
            baixo_i, baixo = i, v
        if direcao != "desce" and alto - v >= MIN_MOVIMENTO:
            viradas.append((alto_i, alto, "topo"))
            direcao, baixo_i, baixo = "desce", i, v
        elif direcao != "sobe" and v - baixo >= MIN_MOVIMENTO:
            viradas.append((baixo_i, baixo, "fundo"))
            direcao, alto_i, alto = "sobe", i, v
    if direcao == "sobe":
        viradas.append((alto_i, alto, "topo"))
    elif direcao == "desce":
        viradas.append((baixo_i, baixo, "fundo"))
    return viradas


def segmentar_repeticoes(serie: list) -> list[Repeticao]:
    """Uma repetição para cada fundo seguido de um topo (flexiona e volta a estender). Cada uma é medida sozinha:
    uma repetição rasa entre repetições fundas também conta (e pode ser apontada), o que não acontecia quando o
    limiar dependia da amplitude total do vídeo. Funciona também para quem começa flexionado (cadeira extensora)."""
    viradas = _pontos_de_virada(serie)
    repeticoes = []
    for k, (i, angulo, tipo) in enumerate(viradas):
        if tipo != "fundo" or k + 1 >= len(viradas):
            continue  # termina flexionado: a última descida não virou repetição
        topo_i, topo, _ = viradas[k + 1]
        inicio_i = viradas[k - 1][0] if k > 0 else 0
        repeticoes.append(Repeticao(len(repeticoes) + 1, i, angulo, topo, inicio_i, topo_i))
    return repeticoes


PREPARACAO_JOELHO_MAIS_RASO = 40.0  # graus a mais no fundo que a mediana das outras repetições
PREPARACAO_TRONCO_MAIS_INCLINADO = 25.0  # graus a mais de inclinação do tronco que a mediana das outras


def _tronco_maximo(rep: Repeticao, tronco: list) -> float | None:
    valores = [v for v in tronco[rep.inicio_i:rep.fim_i + 1] if v is not None]
    return max(valores) if valores else None


def separar_preparacao(repeticoes: list[Repeticao], tronco: list) -> tuple[list[Repeticao], list[Repeticao]]:
    """Separa da contagem os movimentos de preparação no início e no fim do vídeo (pegar e soltar o peso).

    Num vídeo real, curvar-se para pegar os kettlebells virava uma "1ª repetição" rasa, com alerta de amplitude
    curta. O que a distingue é a combinação: bem mais rasa que as outras E com o tronco bem mais inclinado
    (curvar-se não é agachar). Uma última repetição rasa por cansaço mantém o tronco parecido com o das outras,
    então continua contada e apontada. Só vale com 3 movimentos ou mais e com o tronco medido.
    Devolve (repetições renumeradas, movimentos de preparação)."""
    if len(repeticoes) < 3:
        return repeticoes, []
    preparacao = []
    for candidata in {repeticoes[0].numero: repeticoes[0], repeticoes[-1].numero: repeticoes[-1]}.values():
        outras = [x for x in repeticoes if x.numero != candidata.numero]
        troncos = [t for x in outras if (t := _tronco_maximo(x, tronco)) is not None]
        tronco_candidata = _tronco_maximo(candidata, tronco)
        if tronco_candidata is None or not troncos:
            continue
        mais_rasa = candidata.fundo - median(x.fundo for x in outras) > PREPARACAO_JOELHO_MAIS_RASO
        mais_curvada = tronco_candidata - median(troncos) > PREPARACAO_TRONCO_MAIS_INCLINADO
        if mais_rasa and mais_curvada:
            preparacao.append(candidata)
    validas = [x for x in repeticoes if x not in preparacao]
    return [replace(x, numero=n) for n, x in enumerate(validas, start=1)], preparacao


def rastreamento_instavel(serie_bruta: list, serie_suave: list) -> bool:
    """True quando o rastreamento é ruim demais para julgar a execução (ângulo da câmera, iluminação, pessoa
    deitada). Mede o ruído: quanto a série crua se afasta, em média, da suavizada pela mediana. Em vídeos reais
    bem rastreados ficou em 0,5° a 1°; num sinal caótico, acima de 10°. (A versão anterior contava inversões de
    direção e barrava vídeos bons, porque a 15 quadros/s cada tremida de 1° contava como inversão.)"""
    residuos = [abs(b - s) for b, s in zip(serie_bruta, serie_suave) if b is not None and s is not None]
    if len(residuos) < 4:
        return True
    return sum(residuos) / len(residuos) > RUIDO_MAX


def membros_fora_do_quadro(deteccoes: list, articulacao: str, largura: int, altura: int) -> bool:
    """True quando os pontos que formam a articulação avaliada ficam fora (ou colados na borda) do quadro em mais
    da metade dos quadros com pessoa: o modelo "completa" a parte cortada e o ângulo não é confiável."""
    margem_x, margem_y = largura * 0.02, altura * 0.02
    fora = lambda p: p[0] < margem_x or p[0] > largura - margem_x or p[1] < margem_y or p[1] > altura - margem_y  # noqa: E731
    indices = {i for nome, trio in ANGULOS.items() if nome.startswith(articulacao) for i in trio}
    com_pessoa = [d for d in deteccoes if d is not None]
    if not com_pessoa:
        return False
    cortados = sum(1 for d in com_pessoa if any(fora(d.pontos[i]) for i in indices))
    return cortados > len(com_pessoa) / 2


# ---------------------------------------------------------------- diagnóstico

def _segundos(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def problemas_da_repeticao(rep: Repeticao, regra: Regra, tronco: list) -> list[str]:
    art = NOME_ARTICULACAO[regra.articulacao]
    problemas = []
    if regra.fundo_max is not None and rep.fundo > regra.fundo_max:
        problemas.append(f"amplitude curta: o {art} flexionou só até {rep.fundo:.0f}° "
                         f"(o esperado é {regra.fundo_max:.0f}° ou menos)")
    if regra.topo_min is not None and rep.topo < regra.topo_min:
        problemas.append(f"extensão incompleta: o {art} chegou só a {rep.topo:.0f}° no topo "
                         f"(o esperado é {regra.topo_min:.0f}° ou mais)")
    inclinacoes = [v for v in tronco[rep.inicio_i:rep.fim_i + 1] if v is not None]
    if regra.tronco_max is not None and inclinacoes and max(inclinacoes) > regra.tronco_max:
        problemas.append(f"tronco inclinou até {max(inclinacoes):.0f}° (máximo recomendado: {regra.tronco_max:.0f}°)")
    return problemas


def detalhar_repeticoes(repeticoes: list[Repeticao], regra: Regra, tronco: list, tempos: list) -> list[dict]:
    return [{"numero": r.numero, "t": round(tempos[r.fundo_i], 2), "momento": _segundos(tempos[r.fundo_i]),
             "fundo": round(r.fundo, 1), "topo": round(r.topo, 1), "quadro": r.fundo_i,
             "tronco_max": None if (t := _tronco_maximo(r, tronco)) is None else round(t, 1),
             "problemas": problemas_da_repeticao(r, regra, tronco)} for r in repeticoes]


def _quais(numeros: list[int]) -> str:
    return ", ".join(f"{n}ª" for n in numeros)


@dataclass(frozen=True)
class CondicoesDoVideo:
    """O que se sabe sobre a gravação, e que decide o que dá para avaliar."""
    pct_pessoa: float            # fração dos quadros em que a pessoa foi detectada
    fps_efetivo: float           # quadros analisados por segundo de vídeo
    angulos_3d: bool             # o modelo estima profundidade
    instavel: bool = False       # rastreamento ruidoso demais
    de_frente: bool = False      # plano frontal (de frente ou de costas para a câmera), e não de lado
    corpo_cortado: bool = False  # a articulação avaliada sai do quadro

    @property
    def execucao_avaliavel(self) -> bool:
        """Com rastreamento instável ou a articulação fora do quadro, não. Filmado de frente, só com ângulos em 3D:
        em 2D o joelho visto de frente parece sempre esticado."""
        return not self.instavel and not self.corpo_cortado and (self.angulos_3d or not self.de_frente)

    @property
    def compara_lados(self) -> bool:
        """Esquerdo x direito só de frente/costas e com o corpo inteiro: de lado, um dos lados fica sempre
        escondido e o modelo estima a posição dele (num vídeo real isso gerou uma falsa diferença de 50°)."""
        return self.de_frente and not self.corpo_cortado


def avisos_da_gravacao(regra: Regra, c: CondicoesDoVideo) -> list[str]:
    """O que na gravação atrapalha a análise (pessoa sumindo, corpo cortado, câmera de frente, rastreamento ruim)."""
    avisos = []
    if c.pct_pessoa < 0.5:
        avisos.append(f"Pessoa detectada em só {c.pct_pessoa:.0%} dos quadros. Filme de lado, com o corpo inteiro no "
                      "enquadramento e boa iluminação.")
    if c.corpo_cortado:
        avisos.append(f"Parte do corpo usada na avaliação do {regra.articulacao} ficou fora do quadro na maior parte "
                      "do vídeo (ex.: pés ou mãos cortados). Grave com o corpo inteiro visível.")
    if c.de_frente:
        avisos.append("O vídeo parece ter sido filmado de frente ou de costas. " + (
            "Os ângulos foram estimados em 3D, mas a precisão é maior com a câmera na lateral do aluno."
            if c.angulos_3d else
            "Os ângulos de joelho, quadril e cotovelo só são medidos com confiança de lado: grave de novo com a "
            "câmera na lateral do aluno."))
    if c.instavel and c.pct_pessoa >= 0.5:  # sem a pessoa no vídeo, o primeiro aviso já explica
        avisos.append("Rastreamento instável: a detecção do corpo oscilou muito neste vídeo (provável ângulo, "
                      "enquadramento ou iluminação). Filme de lado, com o corpo inteiro no quadro e boa luz.")
    if c.execucao_avaliavel and c.fps_efetivo < MIN_FPS_EFETIVO:
        avisos.append(f"Vídeo longo: foram analisados só {c.fps_efetivo:.1f} quadros por segundo e o ponto mais baixo "
                      "de alguma repetição pode ter ficado de fora. Envie trechos de até 30 segundos.")
    return avisos


def alertas(regra: Regra, resumo: dict, detalhes: list[dict], repeticoes: list[Repeticao],
            condicoes: CondicoesDoVideo, preparacao: list[Repeticao] = ()) -> list[str]:
    """Resumo em frases: primeiro o que atrapalhou a gravação, depois o que está errado na execução (o detalhe de
    cada repetição vai em "repeticoes_detalhe")."""
    saida = avisos_da_gravacao(regra, condicoes)
    if not condicoes.execucao_avaliavel:
        return saida  # a execução não pode ser julgada: melhor não arriscar falsos alertas
    if preparacao:
        saida.append(f"{len(preparacao)} movimento(s) no início/fim do vídeo, parecidos com pegar ou soltar o peso, "
                     "não foram contados como repetição.")
    if not regra.especifica:
        saida.append("Exercício sem regra específica: foram avaliadas só as repetições, a simetria e a regularidade, "
                     "sem limites de amplitude.")

    for texto, chave in (("Amplitude curta", "amplitude curta"), ("Extensão incompleta", "extensão incompleta"),
                         ("Tronco muito inclinado", "tronco inclinou")):
        com_problema = [d["numero"] for d in detalhes if any(p.startswith(chave) for p in d["problemas"])]
        if com_problema:
            saida.append(f"{texto} em {len(com_problema)} de {len(detalhes)} repetição(ões) "
                         f"({_quais(com_problema)}). Veja o detalhe de cada repetição abaixo.")

    art = regra.articulacao
    esq, dir_ = resumo.get(f"{art}_esq"), resumo.get(f"{art}_dir")
    if condicoes.compara_lados and esq and dir_ and min(esq["cobertura"], dir_["cobertura"]) >= MIN_COBERTURA_LADO:
        if abs(esq["min"] - dir_["min"]) > 15:
            saida.append(f"Diferença de {abs(esq['min'] - dir_['min']):.0f}° entre os lados no {art} (no ponto mais "
                         "baixo): confira se a carga está equilibrada.")
        if abs(esq["max"] - dir_["max"]) > 15:
            lado = "esquerdo" if esq["max"] < dir_["max"] else "direito"
            saida.append(f"Assimetria na extensão: o lado {lado} estende {abs(esq['max'] - dir_['max']):.0f}° a menos "
                         "que o outro no topo.")

    if len(repeticoes) >= 2:
        fundos = [r.fundo for r in repeticoes]
        amplitudes = [r.topo - r.fundo for r in repeticoes]
        if max(fundos) - min(fundos) > 25:
            saida.append(f"Repetições desiguais: a profundidade variou {max(fundos) - min(fundos):.0f}° entre elas. "
                         "Procure manter a mesma amplitude em todas.")
        if min(amplitudes) < 0.6 * max(amplitudes):
            parciais = [r.numero for r in repeticoes if r.topo - r.fundo < 0.6 * max(amplitudes)]
            saida.append(f"Repetição parcial ({_quais(parciais)}): amplitude bem menor que a das outras.")
    return saida


def escolher_pessoa(caixas: list, anterior) -> int | None:
    """Índice da pessoa a seguir no quadro. Sem histórico, a maior (quem está sendo filmado costuma estar mais
    perto da câmera); depois, a que mais se sobrepõe à do quadro anterior, para não pular para outra pessoa da
    academia ao fundo. caixas: [x1, y1, x2, y2] das pessoas já filtradas por confiança."""
    if not caixas:
        return None
    area = lambda c: max(0.0, c[2] - c[0]) * max(0.0, c[3] - c[1])  # noqa: E731
    if anterior is not None:
        sobreposicoes = [_iou(c, anterior) for c in caixas]
        melhor = int(np.argmax(sobreposicoes))
        if sobreposicoes[melhor] > 0.1:
            return melhor
    return int(np.argmax([area(c) for c in caixas]))


def _iou(a, b) -> float:
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    uniao = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / uniao if uniao > 0 else 0.0
