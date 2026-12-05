"""Trilha de auditoria: quem fez o quê nas operações sensíveis (tabela auditoria, migração 013).

Operações registradas: mensalidades (baixa, reabertura, recusa de informe, cancelamento), matrículas (criação e
mudança de situação), planos (criação e alteração) e usuários (criação, aprovação/desativação, troca de perfil e
desligamento do 2FA por quem perdeu o celular).

O registro entra na MESMA transação da ação e não faz commit: quem chama registra junto com a ação, e o commit da
ação grava os dois. Se a ação for recusada (409, 404), a transação não é confirmada e nada fica registrado.
"""
from dataclasses import dataclass
from datetime import date

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from ..models import Usuario
from ..reflexao import tabela
from .academia import dia_local, utc


@dataclass(frozen=True)
class Acao:
    rotulo: str    # como aparece na tela de auditoria
    entidade: str  # o que o entidade_id identifica


PAGAMENTO_BAIXA = "pagamento.baixa"
PAGAMENTO_REABRIR = "pagamento.reabrir"
PAGAMENTO_RECUSAR_INFORME = "pagamento.recusar_informe"
PAGAMENTO_CANCELAR = "pagamento.cancelar"
MATRICULA_CRIAR = "matricula.criar"
MATRICULA_SITUACAO = "matricula.situacao"
PLANO_CRIAR = "plano.criar"
PLANO_ALTERAR = "plano.alterar"
USUARIO_CRIAR = "usuario.criar"
USUARIO_ALTERAR = "usuario.alterar"
USUARIO_2FA_DESLIGAR = "usuario.2fa_desligar"

ACOES = {
    PAGAMENTO_BAIXA: Acao("Deu baixa na mensalidade", "mensalidade"),
    PAGAMENTO_REABRIR: Acao("Reabriu a mensalidade", "mensalidade"),
    PAGAMENTO_RECUSAR_INFORME: Acao("Recusou o pagamento informado", "mensalidade"),
    PAGAMENTO_CANCELAR: Acao("Cancelou a mensalidade", "mensalidade"),
    MATRICULA_CRIAR: Acao("Criou matrícula", "matrícula"),
    MATRICULA_SITUACAO: Acao("Mudou a situação da matrícula", "matrícula"),
    PLANO_CRIAR: Acao("Criou plano", "plano"),
    PLANO_ALTERAR: Acao("Alterou plano", "plano"),
    USUARIO_CRIAR: Acao("Criou usuário", "usuário"),
    USUARIO_ALTERAR: Acao("Alterou usuário", "usuário"),
    USUARIO_2FA_DESLIGAR: Acao("Desligou a verificação em duas etapas", "usuário"),
}
ACOES_PAGAMENTO = (PAGAMENTO_BAIXA, PAGAMENTO_REABRIR, PAGAMENTO_RECUSAR_INFORME, PAGAMENTO_CANCELAR)
MAX_DETALHE = 300  # tamanho da coluna detalhe


def _auditoria():
    auditoria = tabela("auditoria")
    if auditoria is None:
        raise RuntimeError("tabela auditoria não existe: rode banco/013_limites_e_auditoria.sql e reinicie o backend")
    return auditoria


def registrar(db: Session, autor: Usuario, acao: str, entidade_id: int, detalhe: str | None = None) -> None:
    if acao not in ACOES:
        raise ValueError(f"ação de auditoria desconhecida: {acao}")
    db.execute(insert(_auditoria()).values(usuario_id=autor.id, usuario_nome=autor.nome, acao=acao,
                                           entidade_id=entidade_id,
                                           detalhe=detalhe[:MAX_DETALHE] if detalhe else None))


def mudancas(antes: dict, depois: dict, rotulos: dict) -> str | None:
    """"Valor: 120 → 130; Ativo: sim → não" só com os campos que mudaram (None se nada mudou)."""
    texto = lambda v: "sim" if v is True else "não" if v is False else "—" if v is None else str(v)  # noqa: E731
    partes = [f"{rotulo}: {texto(antes.get(campo))} → {texto(depois.get(campo))}"
              for campo, rotulo in rotulos.items() if antes.get(campo) != depois.get(campo)]
    return "; ".join(partes) or None


def _linha(l) -> dict:
    acao = ACOES.get(l.acao)
    return {"id": l.id, "em": utc(l.criado_em), "usuario_id": l.usuario_id, "usuario": l.usuario_nome,
            "acao": l.acao, "acao_rotulo": acao.rotulo if acao else l.acao,
            "entidade": acao.entidade if acao else None, "entidade_id": l.entidade_id, "detalhe": l.detalhe}


def historico_do_pagamento(db: Session, pagamento_id: int) -> list[dict]:
    """Ações da equipe sobre a mensalidade, da mais recente para a mais antiga."""
    auditoria = _auditoria()
    linhas = db.execute(select(auditoria).where(auditoria.c.acao.in_(ACOES_PAGAMENTO),
                                                auditoria.c.entidade_id == pagamento_id)
                        .order_by(auditoria.c.criado_em.desc(), auditoria.c.id.desc())).all()
    return [_linha(l) for l in linhas]


@dataclass(frozen=True)
class FiltroAuditoria:
    usuario_id: int | None = None
    acao: str | None = None
    de: date | None = None   # dias no fuso da academia, inclusive
    ate: date | None = None


def consulta(filtro: FiltroAuditoria):
    """Registros que atendem ao filtro, do mais recente para o mais antigo (para paginar)."""
    auditoria = _auditoria()
    q = select(auditoria).order_by(auditoria.c.criado_em.desc(), auditoria.c.id.desc())
    dia = dia_local(auditoria.c.criado_em)
    if filtro.usuario_id is not None:
        q = q.where(auditoria.c.usuario_id == filtro.usuario_id)
    if filtro.acao:
        q = q.where(auditoria.c.acao == filtro.acao)
    if filtro.de:
        q = q.where(dia >= filtro.de)
    if filtro.ate:
        q = q.where(dia <= filtro.ate)
    return q


def para_tela(linhas) -> list[dict]:
    return [_linha(l) for l in linhas]


def autores(db: Session) -> list[dict]:
    """Quem já aparece na auditoria (para o filtro por usuário), com o nome do registro mais recente de cada um."""
    auditoria = _auditoria()
    ultimos = (select(auditoria.c.usuario_id, auditoria.c.usuario_nome)
               .where(auditoria.c.usuario_id.is_not(None))
               .distinct(auditoria.c.usuario_id)
               .order_by(auditoria.c.usuario_id, auditoria.c.criado_em.desc())).subquery()
    linhas = db.execute(select(ultimos).order_by(ultimos.c.usuario_nome)).all()
    return [{"id": i, "nome": n} for i, n in linhas]


def acoes_disponiveis() -> list[dict]:
    return [{"codigo": codigo, "rotulo": a.rotulo} for codigo, a in ACOES.items()]
