"""Tela "Auditoria" (administrador): quem fez o quê nas operações sensíveis, com filtros e paginação."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import exige_perfis
from ..services import auditoria
from ..services.paginacao import Paginacao, pagina, paginar

router = APIRouter(prefix="/auditoria", tags=["auditoria"], dependencies=[Depends(exige_perfis("administrador"))])


@router.get("")
def consultar(usuario_id: int | None = None, acao: str | None = None, de: date | None = None, ate: date | None = None,
              paginacao: Paginacao = Depends(), db: Session = Depends(get_db)):
    """Registros do mais recente para o mais antigo. de/ate: dias no fuso da academia, inclusive."""
    if acao and acao not in auditoria.ACOES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Ação desconhecida.")
    if de and ate and de > ate:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "A data inicial é depois da final.")
    filtro = auditoria.FiltroAuditoria(usuario_id=usuario_id, acao=acao or None, de=de, ate=ate)
    linhas, total = paginar(db, auditoria.consulta(filtro), paginacao)
    return jsonable_encoder(pagina(auditoria.para_tela(linhas), total, paginacao))


@router.get("/opcoes")
def opcoes(db: Session = Depends(get_db)):
    """Valores dos filtros da tela: as ações registráveis e quem já aparece na auditoria."""
    return {"acoes": auditoria.acoes_disponiveis(), "usuarios": auditoria.autores(db)}
