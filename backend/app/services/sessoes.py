"""Encerrar sessões antes do vencimento do token (migração 015).

O JWT vale sozinho até "exp"; sem isto, "Sair" só apagava o token do navegador e uma cópia roubada continuava
entrando por até 7 dias. Agora:
- "Sair" grava o jti do token em sessoes_revogadas até a hora em que ele venceria;
- "Sair de todos os aparelhos" grava em usuarios.sessoes_validas_desde e todo token emitido antes cai.
A rotina periódica apaga as revogações cujo token já venceu.
"""
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as insert_pg
from sqlalchemy.orm import Session

from ..database import engine
from ..models import Usuario
from ..reflexao import tabela


def _revogadas():
    revogadas = tabela("sessoes_revogadas")
    if revogadas is None:
        raise RuntimeError("tabela sessoes_revogadas não existe: rode banco/015_sessoes_e_2fa.sql e reinicie o backend")
    return revogadas


def _data(segundos_epoch) -> datetime:
    return datetime.fromtimestamp(int(segundos_epoch), timezone.utc)


def encerrada(db: Session, usuario: Usuario, dados_token: dict) -> bool:
    """True se o token foi revogado pelo "Sair" ou emitido antes do último "Sair de todos os aparelhos"."""
    desde = usuario.sessoes_validas_desde
    # "iat" vem em segundos inteiros: um token do mesmo segundo do "Sair de todos" também cai (lado seguro)
    if desde is not None and _data(dados_token["iat"]) < desde:
        return True
    revogadas = _revogadas()
    return db.scalar(select(revogadas.c.jti).where(revogadas.c.jti == dados_token["jti"])) is not None


def encerrar(db: Session, usuario: Usuario, dados_token: dict) -> None:
    """Só esta sessão. Repetir não dá erro (o navegador pode mandar o "Sair" duas vezes)."""
    revogadas = _revogadas()
    db.execute(insert_pg(revogadas).values(jti=dados_token["jti"], usuario_id=usuario.id,
                                           expira_em=_data(dados_token["exp"]))
               .on_conflict_do_nothing(index_elements=["jti"]))
    db.commit()


def encerrar_todas(db: Session, usuario: Usuario) -> None:
    """Todos os aparelhos, inclusive este. As API keys não mudam: têm tela própria para revogar."""
    usuario.sessoes_validas_desde = func.now()
    db.commit()


def apagar_vencidas() -> int:
    """Revogações de tokens que já venceram sozinhos não servem mais (chamado pela rotina periódica)."""
    revogadas = _revogadas()
    with engine.begin() as conn:
        return conn.execute(delete(revogadas).where(revogadas.c.expira_em <= func.now())).rowcount
