"""Relatório de calibração da análise de postura:  python calibrar_postura.py

Compara o que o sistema apontou com a avaliação dos instrutores (tela Análise de postura > "Sua avaliação") e
sugere, para cada regra, o limite de ângulo que mais concorda com eles. Não altera nada: para aplicar uma sugestão,
ajuste REGRAS em app/ai/postura_regras.py e rode os testes. O mesmo relatório está em GET /postura/calibracao.
"""
from app.database import SessionLocal
from app.services.postura_avaliacao import relatorio_de_calibracao


def _graus(v) -> str:
    return "—" if v is None else f"{v:.0f}°"


def _pct(v) -> str:
    return "—" if v is None else f"{v:.0%}"


def main() -> None:
    with SessionLocal() as db:
        rel = relatorio_de_calibracao(db)
    print(f"Repetições avaliadas pelos instrutores: {rel['repeticoes_avaliadas']}")
    print(f"Concordância geral (sistema x instrutor): {_pct(rel['concordancia'])}\n")
    if not rel["criterios"]:
        print("Ainda não há avaliações. Avalie as repetições na tela de análise de postura.")
        return
    print("| Movimento | Critério | Com o erro | Corretas | Limite atual | Acerto atual | Limite sugerido | Acerto sugerido |")
    print("|---|---|---|---|---|---|---|---|")
    for l in rel["criterios"]:
        print(f"| {l['movimento']} | {l['criterio']} | {l['com_erro']} | {l['corretas']} | {_graus(l['limite_atual'])} "
              f"| {_pct(l['acerto_atual'])} | {_graus(l['limite_sugerido'])} | {_pct(l['acerto_sugerido'])} |")
    print(f"\nSugestão só com pelo menos {rel['min_por_grupo']} repetições com o erro e {rel['min_por_grupo']} corretas.")


if __name__ == "__main__":
    main()
