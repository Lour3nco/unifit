"""Calibração das regras da análise de postura com a avaliação dos instrutores (etapa 3, docs/postura.md).

Para cada repetição avaliada, o instrutor disse se estava correta ou qual era o erro. Para cada movimento e
critério (amplitude curta, extensão incompleta, tronco inclinado), comparamos o ângulo medido nas repetições em que
o instrutor apontou aquele erro com o das que ele marcou como corretas, e sugerimos o limite que mais concorda com
ele. A sugestão não muda as regras sozinha: quem decide é a equipe, ajustando REGRAS em postura_regras.py.

Funções puras (sem banco): testadas em tests/test_postura_calibracao.py.
"""
from dataclasses import dataclass

from .postura_regras import REGRAS


@dataclass(frozen=True)
class Criterio:
    problema: str        # como o instrutor marca (e como aparece no relatório)
    medida: str          # campo da repetição no resultado da análise
    limite_da_regra: str  # atributo de Regra com o limite atual
    erro_acima: bool     # True: é erro quando a medida passa do limite; False: quando fica abaixo


CRITERIOS = (
    Criterio("amplitude curta", "fundo", "fundo_max", erro_acima=True),
    Criterio("extensão incompleta", "topo", "topo_min", erro_acima=False),
    Criterio("tronco inclinado", "tronco_max", "tronco_max", erro_acima=True),
)
PROBLEMAS = tuple(c.problema for c in CRITERIOS) + ("outro",)  # opções do instrutor quando a repetição está errada
MIN_POR_GRUPO = 5  # repetições com o erro e corretas necessárias (cada grupo) para sugerir um limite


@dataclass(frozen=True)
class RepeticaoAvaliada:
    """Uma repetição medida pelo sistema e avaliada por um instrutor."""
    movimento: str
    medidas: dict          # fundo, topo, tronco_max (graus) medidos na análise
    correta: bool          # opinião do instrutor
    problema: str | None   # erro apontado pelo instrutor, quando não está correta
    sistema_apontou: bool  # o sistema tinha apontado algum problema nesta repetição


def acerto_balanceado(limite: float, com_erro: list[float], corretas: list[float], erro_acima: bool) -> float:
    """Média entre a fração de erros que o limite pega e a de repetições corretas que ele deixa passar.
    Balanceada porque costuma haver muito mais repetições corretas que erradas."""
    acusa = (lambda v: v > limite) if erro_acima else (lambda v: v < limite)
    pega = sum(acusa(v) for v in com_erro) / len(com_erro)
    poupa = sum(not acusa(v) for v in corretas) / len(corretas)
    return (pega + poupa) / 2


def melhor_limite(com_erro: list[float], corretas: list[float], erro_acima: bool) -> tuple[float, float]:
    """(limite, acerto balanceado) que melhor separa os dois grupos. Candidatos: pontos médios entre valores
    medidos vizinhos. Empate: o limite mais perto do meio dos grupos (mais robusto a medições novas)."""
    valores = sorted(set(com_erro) | set(corretas))
    candidatos = [(a + b) / 2 for a, b in zip(valores, valores[1:])] or valores
    meio = (sum(com_erro) / len(com_erro) + sum(corretas) / len(corretas)) / 2
    melhor = max(candidatos, key=lambda c: (acerto_balanceado(c, com_erro, corretas, erro_acima), -abs(c - meio)))
    return round(melhor, 1), round(acerto_balanceado(melhor, com_erro, corretas, erro_acima), 3)


def _limite_atual(movimento: str, criterio: Criterio):
    regra = next((r for r in REGRAS if r.movimento == movimento), None)
    return getattr(regra, criterio.limite_da_regra) if regra else None


def relatorio(avaliadas: list[RepeticaoAvaliada]) -> dict:
    """Concordância geral entre sistema e instrutores e, por movimento e critério, o limite atual e o sugerido."""
    concordancia = (sum(a.sistema_apontou == (not a.correta) for a in avaliadas) / len(avaliadas)
                    if avaliadas else None)
    linhas = []
    for movimento in sorted({a.movimento for a in avaliadas}):
        do_movimento = [a for a in avaliadas if a.movimento == movimento]
        for criterio in CRITERIOS:
            com_erro = [a.medidas[criterio.medida] for a in do_movimento
                        if a.problema == criterio.problema and a.medidas.get(criterio.medida) is not None]
            corretas = [a.medidas[criterio.medida] for a in do_movimento
                        if a.correta and a.medidas.get(criterio.medida) is not None]
            if not com_erro and not corretas:
                continue
            atual = _limite_atual(movimento, criterio)
            linha = {"movimento": movimento, "criterio": criterio.problema, "com_erro": len(com_erro),
                     "corretas": len(corretas), "limite_atual": atual,
                     "acerto_atual": (round(acerto_balanceado(atual, com_erro, corretas, criterio.erro_acima), 3)
                                      if atual is not None and com_erro and corretas else None),
                     "limite_sugerido": None, "acerto_sugerido": None}
            if len(com_erro) >= MIN_POR_GRUPO and len(corretas) >= MIN_POR_GRUPO:
                linha["limite_sugerido"], linha["acerto_sugerido"] = melhor_limite(com_erro, corretas,
                                                                                  criterio.erro_acima)
            linhas.append(linha)
    return {"repeticoes_avaliadas": len(avaliadas),
            "concordancia": None if concordancia is None else round(concordancia, 3),
            "min_por_grupo": MIN_POR_GRUPO, "criterios": linhas}
