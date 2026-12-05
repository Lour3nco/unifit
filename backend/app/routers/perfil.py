"""Tela "Meu perfil": vale para todos os perfis (aluno, recepção, instrutor, administrador)."""
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, Response, UploadFile, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from .. import limite
from ..database import get_db
from ..deps import usuario_atual
from ..models import Usuario
from ..schemas import CodigoDoisFatoresIn, DesligarDoisFatoresIn, PerfilIn, TrocarEmailIn, TrocarSenhaIn
from ..security import criar_token
from ..services import dois_fatores
from ..services import perfil as svc

router = APIRouter(prefix="/perfil", tags=["meu perfil"])


@router.get("")
def ver(db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_atual)):
    return jsonable_encoder(svc.ver(db, usuario))


@router.put("")
def salvar(dados: PerfilIn, db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_atual)):
    return jsonable_encoder(svc.salvar(db, usuario, dados))


@router.get("/foto")
def foto(db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_atual)):
    """A própria foto (WebP). Pede login, então o app busca com o token e mostra como blob."""
    dados = db.query(Usuario.foto).filter(Usuario.id == usuario.id).scalar()
    if not dados:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sem foto.")
    return Response(dados, media_type="image/webp", headers={"Cache-Control": "private, no-store"})


@router.put("/foto")
def enviar_foto(foto: UploadFile = File(...), db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_atual)):
    dados = foto.file.read(svc.FOTO_MAX_BYTES + 1)  # lê no máximo 2 MB + 1 byte: maior que isso é recusado
    svc.salvar_foto(db, usuario, dados)
    return {"mensagem": "Foto atualizada.", "foto_versao": svc.versao_foto(usuario)}


@router.delete("/foto")
def apagar_foto(db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_atual)):
    svc.remover_foto(db, usuario)
    return {"mensagem": "Foto removida.", "foto_versao": None}


@router.post("/senha")
def trocar_senha(dados: TrocarSenhaIn, request: Request, tarefas: BackgroundTasks, db: Session = Depends(get_db),
                 usuario: Usuario = Depends(usuario_atual)):
    """Troca a senha e devolve um token novo para ESTE aparelho; os outros aparelhos saem (S3)."""
    svc.trocar_senha(db, usuario, dados.senha_atual, dados.nova_senha, limite.ip_do_cliente(request))
    tarefas.add_task(svc.aviso_senha_trocada, usuario.email, usuario.nome)
    return {"mensagem": "Senha alterada. Os outros aparelhos conectados foram desconectados.",
            "access_token": criar_token(usuario.id, svc._perfil(usuario), usuario.senha_hash)}


@router.post("/email")
def trocar_email(dados: TrocarEmailIn, request: Request, tarefas: BackgroundTasks, db: Session = Depends(get_db),
                 usuario: Usuario = Depends(usuario_atual)):
    novo, link = svc.pedir_troca_email(db, usuario, dados.novo_email, dados.senha_atual,
                                       limite.ip_do_cliente(request))
    tarefas.add_task(svc.email_confirmacao, novo, usuario.nome, link)
    return {"mensagem": f"Enviamos um link de confirmação para {novo}. O e-mail só muda depois do clique "
                        "(o link vale por 1 hora).", "email_pendente": novo}


# ---- verificação em duas etapas (aplicativo autenticador) ----

@router.post("/dois-fatores/iniciar")
def iniciar_dois_fatores(db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_atual)):
    """Gera o segredo e o endereço do QR code. Só liga depois de /ativar com um código certo."""
    return dois_fatores.iniciar(db, usuario)


@router.post("/dois-fatores/ativar")
def ativar_dois_fatores(dados: CodigoDoisFatoresIn, request: Request, db: Session = Depends(get_db),
                        usuario: Usuario = Depends(usuario_atual)):
    dois_fatores.ativar(db, usuario, dados.codigo, limite.ip_do_cliente(request))
    return {"mensagem": "Verificação em duas etapas ligada. No próximo login, o app vai pedir o código."}


@router.post("/dois-fatores/desativar")
def desativar_dois_fatores(dados: DesligarDoisFatoresIn, request: Request, db: Session = Depends(get_db),
                           usuario: Usuario = Depends(usuario_atual)):
    dois_fatores.desativar(db, usuario, dados.senha_atual, dados.codigo, limite.ip_do_cliente(request))
    return {"mensagem": "Verificação em duas etapas desligada."}
