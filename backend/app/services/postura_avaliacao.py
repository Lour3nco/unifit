"""Avaliação do instrutor nas repetições da análise de postura (migração 014) e o relatório de calibração.

As medidas de cada repetição já ficam no resultado da análise (resultado.repeticoes_detalhe), então a calibração
não precisa guardar os vídeos.
"""
from fastapi import HTTPException, status
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from ..ai.postura_calibracao import PROBLEMAS, RepeticaoAvaliada, relatorio
from ..models import Usuario
from ..reflexao import tabela
from .academia import utc


def _avaliacoes():
    avaliacoes = tabela("postura_avaliacoes")
    if avaliacoes is None:
        raise RuntimeError("tabela postura_avaliacoes não existe: rode banco/014_avaliacao_postura.sql e reinicie o backend")
    return avaliacoes


def da_sessao(db: Session, sessao_id: int) -> list[dict]:
    av = _avaliacoes()
    linhas = db.execute(select(av).where(av.c.sessao_id == sessao_id).order_by(av.c.repeticao)).all()
    return [{"repeticao": l.repeticao, "correta": l.correta, "problema": l.problema,
             "avaliado_por": l.avaliado_por_nome, "em": utc(l.criado_em)} for l in linhas]


def salvar(db: Session, sessao_id: int, avaliador: Usuario, repeticoes: list) -> list[dict]:
    """Substitui a avaliação da análise inteira (o instrutor pode revisar). Só repetições que existem no resultado."""
    sp = tabela("sessoes_postura")
    sessao = db.execute(select(sp.c.status, sp.c.resultado).where(sp.c.id == sessao_id)).first()
    if not sessao:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Análise não encontrada.")
    existentes = {d["numero"] for d in ((sessao.resultado or {}).get("repeticoes_detalhe") or [])}
    if sessao.status != "concluida" or not existentes:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Esta análise não tem repetições avaliáveis (análise antiga, com erro ou sem execução julgável).")
    numeros = [r.repeticao for r in repeticoes]
    if len(set(numeros)) != len(numeros) or not set(numeros) <= existentes:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Repetição inexistente ou repetida na avaliação.")
    av = _avaliacoes()
    db.execute(delete(av).where(av.c.sessao_id == sessao_id))
    if repeticoes:
        db.execute(insert(av), [{"sessao_id": sessao_id, "repeticao": r.repeticao, "correta": r.correta,
                                 "problema": None if r.correta else r.problema, "avaliado_por": avaliador.id,
                                 "avaliado_por_nome": avaliador.nome} for r in repeticoes])
    db.commit()
    return da_sessao(db, sessao_id)


def repeticoes_avaliadas(db: Session) -> list[RepeticaoAvaliada]:
    """Cada repetição avaliada, com as medidas do sistema e a opinião do instrutor."""
    av, sp = _avaliacoes(), tabela("sessoes_postura")
    linhas = db.execute(select(av.c.repeticao, av.c.correta, av.c.problema, sp.c.resultado)
                        .select_from(av.join(sp, sp.c.id == av.c.sessao_id))).all()
    saida = []
    for l in linhas:
        resultado = l.resultado or {}
        detalhe = next((d for d in resultado.get("repeticoes_detalhe") or [] if d["numero"] == l.repeticao), None)
        if detalhe is None or not resultado.get("movimento"):
            continue
        saida.append(RepeticaoAvaliada(
            movimento=resultado["movimento"], correta=l.correta, problema=l.problema,
            medidas={k: detalhe.get(k) for k in ("fundo", "topo", "tronco_max")},
            sistema_apontou=bool(detalhe.get("problemas"))))
    return saida


def relatorio_de_calibracao(db: Session) -> dict:
    return {**relatorio(repeticoes_avaliadas(db)), "problemas_possiveis": list(PROBLEMAS)}
