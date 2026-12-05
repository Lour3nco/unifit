"""Gestão das API keys do próprio usuário logado. A chave age com o perfil do dono.
A chave completa só é devolvida na criação; depois, só o prefixo fica visível.
Só a equipe tem chaves: integração (SoapUI, planilhas, outro sistema) é trabalho da academia, não do aluno."""
from fastapi import APIRouter, Depends, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import exige_perfis
from ..models import Usuario
from ..schemas import ApiKeyCriarIn
from ..services.chaves import criar_chave, listar_chaves, revogar_chave

router = APIRouter(prefix="/minhas-chaves", tags=["chaves de API"])
equipe = exige_perfis("administrador", "recepcao", "instrutor")


@router.get("")
def listar(db: Session = Depends(get_db), usuario: Usuario = Depends(equipe)):
    return jsonable_encoder(listar_chaves(db, usuario.id))


@router.post("", status_code=status.HTTP_201_CREATED)
def criar(dados: ApiKeyCriarIn, db: Session = Depends(get_db), usuario: Usuario = Depends(equipe)):
    """Cria a chave e devolve o valor completo UMA ÚNICA VEZ (campo "chave"). Guarde-o com segurança."""
    return jsonable_encoder(criar_chave(db, usuario.id, dados.nome, dados.expira_em))


@router.delete("/{chave_id}", status_code=status.HTTP_204_NO_CONTENT)
def revogar(chave_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(equipe)):
    revogar_chave(db, usuario.id, chave_id)
