"""Trilha de auditoria: quem fez o quê no financeiro (tabela auditoria, migração 013).

O registro entra na MESMA transação da ação e não faz commit: quem chama registra antes de executar a ação, e o
commit da ação grava os dois juntos. Se a ação for recusada (409, 404), a transação não é confirmada e nada fica
registrado.
"""
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from ..models import Usuario
from ..reflexao import tabela
from .academia import utc

PAGAMENTO_BAIXA = "pagamento.baixa"
PAGAMENTO_REABRIR = "pagamento.reabrir"
PAGAMENTO_RECUSAR_INFORME = "pagamento.recusar_informe"
PAGAMENTO_CANCELAR = "pagamento.cancelar"
ACOES_PAGAMENTO = (PAGAMENTO_BAIXA, PAGAMENTO_REABRIR, PAGAMENTO_RECUSAR_INFORME, PAGAMENTO_CANCELAR)


def _auditoria():
    auditoria = tabela("auditoria")
    if auditoria is None:
        raise RuntimeError("tabela auditoria não existe: rode banco/013_limites_e_auditoria.sql e reinicie o backend")
    return auditoria


def registrar(db: Session, autor: Usuario, acao: str, entidade_id: int, detalhe: str | None = None) -> None:
    db.execute(insert(_auditoria()).values(usuario_id=autor.id, usuario_nome=autor.nome, acao=acao,
                                           entidade_id=entidade_id, detalhe=detalhe))


def historico_do_pagamento(db: Session, pagamento_id: int) -> list[dict]:
    """Ações da equipe sobre a mensalidade, da mais recente para a mais antiga."""
    auditoria = _auditoria()
    linhas = db.execute(select(auditoria).where(auditoria.c.acao.in_(ACOES_PAGAMENTO),
                                                auditoria.c.entidade_id == pagamento_id)
                        .order_by(auditoria.c.criado_em.desc(), auditoria.c.id.desc())).all()
    return [{"acao": l.acao, "usuario": l.usuario_nome, "em": utc(l.criado_em), "detalhe": l.detalhe} for l in linhas]
