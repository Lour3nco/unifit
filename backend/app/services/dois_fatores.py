"""Verificação em duas etapas (2FA) com aplicativo autenticador (migração 015).

Disponível para todos os perfis e recomendada para o administrador, que pode tudo no sistema. Com ela ligada, a
senha sozinha não abre sessão: o login devolve um "desafio" e a sessão só sai com o código de 6 dígitos do celular.

- Configurar: "iniciar" gera o segredo (QR code na tela) e "ativar" só liga depois de um código certo, então
  ninguém fica trancado por ter lido o QR errado.
- Códigos errados contam no mesmo limite do login (5 por conta em 15 min): 1 milhão de combinações não dá para
  testar uma a uma.
- O mesmo código não entra duas vezes (totp_ultimo_passo).
- Perdeu o celular: o administrador desliga o 2FA da conta (fica na auditoria). O 2FA do próprio administrador,
  outro administrador desliga.
"""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from .. import limite, totp
from ..models import Usuario
from . import auditoria
from .perfil import conferir_senha_atual


def iniciar(db: Session, usuario: Usuario) -> dict:
    """Gera um segredo novo (ainda desligado) e devolve o que a tela mostra para o aplicativo ler."""
    if usuario.totp_ativo:
        raise HTTPException(status.HTTP_409_CONFLICT, "A verificação em duas etapas já está ligada.")
    usuario.totp_segredo = totp.gerar_segredo()
    db.commit()
    return {"segredo": usuario.totp_segredo, "uri": totp.uri_de_configuracao(usuario.totp_segredo, usuario.email)}


def ativar(db: Session, usuario: Usuario, codigo: str, ip: str) -> None:
    if usuario.totp_ativo:
        raise HTTPException(status.HTTP_409_CONFLICT, "A verificação em duas etapas já está ligada.")
    if not usuario.totp_segredo:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Comece a configuração de novo para gerar o QR code.")
    conferir_codigo(db, usuario, codigo, ip)
    usuario.totp_ativo = True
    db.commit()


def desativar(db: Session, usuario: Usuario, senha_atual: str, codigo: str, ip: str) -> None:
    """Pede a senha E um código: quem pegou o celular desbloqueado ou só sabe a senha não desliga."""
    if not usuario.totp_ativo:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A verificação em duas etapas já está desligada.")
    conferir_senha_atual(usuario, senha_atual, ip)
    conferir_codigo(db, usuario, codigo, ip)
    _desligar(usuario)
    db.commit()


def desativar_de_outro(db: Session, admin: Usuario, alvo: Usuario) -> None:
    """Administrador desliga o 2FA de quem perdeu o celular. Registrado na auditoria, na mesma transação."""
    if alvo.id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Para desligar o seu, use “Meu perfil” (pede a senha e um código).")
    if not alvo.totp_ativo:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Este usuário não usa verificação em duas etapas.")
    _desligar(alvo)
    auditoria.registrar(db, admin, auditoria.USUARIO_2FA_DESLIGAR, alvo.id, alvo.email)
    db.commit()


def conferir_codigo(db: Session, usuario: Usuario, codigo: str, ip: str) -> None:
    """Aceita o código e marca o intervalo como usado; código errado conta como tentativa de login errada."""
    email = usuario.email.lower()
    espera = limite.segundos_bloqueado(email, ip)
    if espera:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Muitas tentativas com o código errado. Tente de novo em alguns minutos.",
                            headers={"Retry-After": str(espera)})
    passo = totp.passo_do_codigo(usuario.totp_segredo or "", codigo, usuario.totp_ultimo_passo)
    if passo is None:
        limite.registrar_falha(email, ip)
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Código inválido ou já usado. Confira o horário do celular e digite o código atual.")
    usuario.totp_ultimo_passo = passo
    db.flush()


def _desligar(usuario: Usuario) -> None:
    usuario.totp_ativo = False
    usuario.totp_segredo = None
    usuario.totp_ultimo_passo = None
