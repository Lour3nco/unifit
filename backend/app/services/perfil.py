"""Tela "Meu perfil" (todos os perfis): foto, dados pessoais, troca de senha e troca de e-mail.

Segurança (docs/perfil.md):
- foto: só JPG/PNG/WebP de verdade (conferido pelo conteúdo, não pela extensão), até 2 MB; o servidor recorta e
  regrava em WebP 256x256, o que descarta metadados (GPS da câmera, etc.) e qualquer conteúdo escondido no arquivo;
- senha e e-mail: exigem a senha atual, com o mesmo limite de tentativas do login;
- e-mail: só troca depois que o dono do NOVO endereço clica no link (uso único, 1 hora); o antigo recebe um aviso.
"""
import hashlib
import io
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import limite
from ..config import FRONTEND_URL
from ..models import Usuario
from ..reflexao import tabela
from ..security import hash_senha, verificar_senha
from .academia import salvar_aluno
from .alunos import aluno_do_usuario
from .notificacoes import enviar_email

FOTO_MAX_BYTES = 2 * 1024 * 1024
FOTO_LADO = 256
FOTO_FORMATOS = {"JPEG", "PNG", "WEBP"}
FOTO_MAX_PIXELS = 40_000_000  # ~ 8000x5000: acima disso é suspeito (bomba de descompressão)
VALIDADE_TROCA_EMAIL = timedelta(hours=1)


# ---------------------------------------------------------------- foto

def processar_foto(dados: bytes) -> bytes:
    """Confere que é mesmo uma imagem aceita e devolve um WebP quadrado de 256x256, sem metadados."""
    if len(dados) > FOTO_MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "A foto pode ter no máximo 2 MB.")
    invalida = HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Envie uma foto JPG, PNG ou WebP.")
    try:
        with Image.open(io.BytesIO(dados)) as img:  # lê só o cabeçalho
            if img.format not in FOTO_FORMATOS:
                raise invalida
            if img.width * img.height > FOTO_MAX_PIXELS:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Foto com resolução grande demais.")
            img.verify()  # confere a estrutura do arquivo
        with Image.open(io.BytesIO(dados)) as img:  # verify() inutiliza o objeto: abre de novo para decodificar
            img = ImageOps.exif_transpose(img)  # foto de celular "deitada" fica em pé
            if img.mode in ("RGBA", "LA", "P"):  # transparência vira fundo escuro (o tema do app)
                fundo = Image.new("RGB", img.size, (25, 25, 25))
                fundo.paste(img.convert("RGBA"), mask=img.convert("RGBA").getchannel("A"))
                img = fundo
            img = ImageOps.fit(img.convert("RGB"), (FOTO_LADO, FOTO_LADO), Image.Resampling.LANCZOS)
            saida = io.BytesIO()
            img.save(saida, "WEBP", quality=85)  # arquivo novo: nada do original (EXIF, GPS...) é copiado
            return saida.getvalue()
    except HTTPException:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError):
        raise invalida


def salvar_foto(db: Session, usuario: Usuario, dados: bytes) -> None:
    usuario.foto = processar_foto(dados)
    usuario.foto_atualizada_em = datetime.now(timezone.utc)
    db.commit()


def remover_foto(db: Session, usuario: Usuario) -> None:
    usuario.foto = None
    usuario.foto_atualizada_em = None
    db.commit()


# ---------------------------------------------------------------- dados

CAMPOS_ALUNO = ("cpf", "data_nascimento", "sexo", "telefone", "altura_cm", "peso_kg")


def ver(db: Session, usuario: Usuario) -> dict:
    aluno = aluno_do_usuario(db, usuario) if _eh_aluno(usuario) else None
    trocas = tabela("email_trocas")
    pendente = db.scalar(select(trocas.c.novo_email).where(
        trocas.c.usuario_id == usuario.id, trocas.c.usado_em.is_(None),
        trocas.c.expira_em > datetime.now(timezone.utc)).order_by(trocas.c.criado_em.desc()).limit(1))
    return {
        "id": usuario.id, "nome": usuario.nome, "email": usuario.email, "perfil": _perfil(usuario),
        "foto_versao": versao_foto(usuario), "email_pendente": pendente,
        "dois_fatores": usuario.totp_ativo,
        "aluno": ({**{c: aluno.get(c) for c in CAMPOS_ALUNO}, "numero_matricula": aluno.get("numero_matricula")}
                  if aluno else None),
    }


def salvar(db: Session, usuario: Usuario, dados) -> dict:
    nome = dados.nome.strip()
    if _eh_aluno(usuario):
        aluno = aluno_do_usuario(db, usuario)
        valores = {c: getattr(dados, c) for c in CAMPOS_ALUNO}
        valores["cpf"] = cpf_permitido(aluno, valores["cpf"])
        if aluno is None:  # conta ainda sem ficha: cria agora (como em "Meus dados")
            salvar_aluno(db, {"nome": nome, "email": usuario.email, "usuario_id": usuario.id, **valores},
                         commit=False)
        else:
            salvar_aluno(db, {"nome": nome, **valores}, aluno["id"], commit=False)
    usuario.nome = nome
    db.commit()
    return ver(db, usuario)


def cpf_permitido(aluno: dict | None, cpf: str | None) -> str | None:
    """O aluno só preenche o CPF se a ficha ainda não tem. Já preenchido: vazio mantém, outro valor é recusado
    (o CPF é o que liga a conta à ficha da recepção; trocar exige a recepção)."""
    atual = (aluno or {}).get("cpf")
    if not atual:
        return cpf
    if cpf not in (None, atual):
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "O CPF não pode ser alterado pelo app. Procure a recepção para corrigir.")
    return atual


# ---------------------------------------------------------------- senha atual (com limite de tentativas)

def conferir_senha_atual(usuario: Usuario, senha: str, ip: str) -> None:
    """Mesmo contador do login: quem pega um celular desbloqueado não testa senhas à vontade por aqui."""
    email = usuario.email.lower()
    espera = limite.segundos_bloqueado(email, ip)
    if espera:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Muitas tentativas com a senha errada. Tente de novo em alguns minutos.",
                            headers={"Retry-After": str(espera)})
    if not verificar_senha(senha, usuario.senha_hash):
        limite.registrar_falha(email, ip)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha atual incorreta.")


def trocar_senha(db: Session, usuario: Usuario, senha_atual: str, nova: str, ip: str) -> None:
    """Muda o hash, então todos os tokens antigos (outros aparelhos) deixam de valer (S3)."""
    conferir_senha_atual(usuario, senha_atual, ip)
    if verificar_senha(nova, usuario.senha_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A nova senha precisa ser diferente da atual.")
    usuario.senha_hash = hash_senha(nova)
    db.commit()
    limite.registrar_sucesso(usuario.email.lower())


def aviso_senha_trocada(email: str, nome: str) -> None:
    enviar_email(email, "UniFit: sua senha foi alterada",
                 f"Olá, {nome.split()[0]}!\n\nA senha da sua conta UniFit acabou de ser alterada e as sessões "
                 "abertas em outros aparelhos foram encerradas.\n\nSe não foi você, use “Esqueci a senha” na tela "
                 "de login para criar uma nova e procure a recepção.")


# ---------------------------------------------------------------- troca de e-mail

def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _email_em_uso(db: Session, email: str, exceto_id: int | None = None) -> bool:
    q = select(Usuario.id).where(func.lower(Usuario.email) == email)
    if exceto_id is not None:
        q = q.where(Usuario.id != exceto_id)
    return db.scalar(q) is not None


def pedir_troca_email(db: Session, usuario: Usuario, novo: str, senha_atual: str, ip: str) -> tuple[str, str]:
    """Confere a senha, registra o pedido e devolve (novo_email, link). O envio fica com quem chama."""
    novo = novo.strip().lower()
    conferir_senha_atual(usuario, senha_atual, ip)
    if novo == usuario.email.lower():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Esse já é o seu e-mail de acesso.")
    if len(novo) > 150:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "E-mail muito longo (máximo 150 caracteres).")
    if _email_em_uso(db, novo):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com este e-mail.")
    if not limite.envio_permitido(f"troca-email:{usuario.id}", ip):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Muitos pedidos de troca de e-mail. Tente mais tarde.")
    trocas = tabela("email_trocas")
    agora = datetime.now(timezone.utc)
    db.execute(update(trocas).where(trocas.c.usuario_id == usuario.id, trocas.c.usado_em.is_(None))
               .values(usado_em=agora))  # só o pedido mais recente vale
    token = secrets.token_urlsafe(32)
    db.execute(insert(trocas).values(usuario_id=usuario.id, novo_email=novo, token_hash=_hash(token),
                                     expira_em=agora + VALIDADE_TROCA_EMAIL))
    db.commit()
    return novo, f"{FRONTEND_URL.rstrip('/')}/confirmar-email?token={token}"


def email_confirmacao(novo: str, nome: str, link: str) -> None:
    enviar_email(novo, "UniFit: confirme seu novo e-mail",
                 f"Olá, {nome.split()[0]}!\n\nPara usar este endereço como e-mail de acesso ao UniFit, acesse:\n"
                 f"{link}\n\nO link vale por 1 hora e só pode ser usado uma vez. Se você não pediu a troca, "
                 "ignore esta mensagem: nada muda na conta.")


def confirmar_troca_email(db: Session, token: str) -> tuple[Usuario, str]:
    """Aplica a troca. Devolve (usuario, e-mail antigo). Link usado, vencido ou inválido: 400."""
    trocas = tabela("email_trocas")
    agora = datetime.now(timezone.utc)
    linha = db.execute(update(trocas).where(trocas.c.token_hash == _hash(token), trocas.c.usado_em.is_(None),
                                            trocas.c.expira_em > agora)
                       .values(usado_em=agora).returning(trocas.c.usuario_id, trocas.c.novo_email)).first()
    invalido = HTTPException(status.HTTP_400_BAD_REQUEST, "Link inválido ou expirado. Peça a troca de novo em “Meu perfil”.")
    if not linha:
        db.rollback()
        raise invalido
    usuario = db.get(Usuario, linha.usuario_id)
    if not usuario or not usuario.ativo:
        db.rollback()
        raise invalido
    if _email_em_uso(db, linha.novo_email, exceto_id=usuario.id):  # alguém se cadastrou com ele no meio-tempo
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Este e-mail passou a ser usado por outra conta.")
    antigo = usuario.email
    usuario.email = linha.novo_email
    alu = tabela("alunos")
    db.execute(update(alu).where(alu.c.usuario_id == usuario.id).values(email=linha.novo_email))  # ficha acompanha
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Este e-mail passou a ser usado por outra conta.")
    return usuario, antigo


def aviso_email_trocado(antigo: str, novo: str, nome: str) -> None:
    enviar_email(antigo, "UniFit: seu e-mail de acesso foi alterado",
                 f"Olá, {nome.split()[0]}!\n\nO e-mail de acesso da sua conta UniFit foi trocado para {novo}. "
                 "A partir de agora, entre com o novo endereço.\n\nSe não foi você, procure a recepção imediatamente.")


# ---------------------------------------------------------------- auxiliares

def versao_foto(usuario: Usuario) -> str | None:
    return usuario.foto_atualizada_em.isoformat() if usuario.foto_atualizada_em else None


def _perfil(usuario: Usuario) -> str:
    from ..perfis import normalizar_perfil
    return normalizar_perfil(usuario.perfil)


def _eh_aluno(usuario: Usuario) -> bool:
    return _perfil(usuario) == "aluno"
