"""Primeiro acesso do aluno cadastrado pela recepção ou pelo administrador.

A recepção cria só a FICHA (tabela alunos), sem conta no app. No login, o aluno clica em "Primeiro acesso",
informa o e-mail da ficha e recebe um link; no link ele cria a senha e a conta nasce ligada à ficha.

Segurança (docs/primeiro-acesso.md):
- só quem lê a caixa de entrada do e-mail da ficha cria a conta (senha direto na tela permitiria a qualquer um
  que soubesse o e-mail de um aluno tomar a conta dele);
- a resposta é sempre a mesma: não revela se o e-mail tem ficha ou conta;
- link de uso único, 24 horas; o banco guarda só o SHA-256 do token;
- quem JÁ tem conta recebe um link de troca de senha (fluxo do "Esqueci a senha"), não uma conta nova.
"""
import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import FRONTEND_URL
from ..database import SessionLocal
from ..reflexao import tabela
from . import recuperacao
from .notificacoes import enviar_email
from .usuarios import criar_usuario

log = logging.getLogger("unifit")
VALIDADE = timedelta(hours=24)


def _tokens():
    tok = tabela("primeiro_acesso_tokens")
    if tok is None:
        raise RuntimeError("tabela primeiro_acesso_tokens não existe: rode banco/012_primeiro_acesso.sql "
                           "e reinicie o backend")
    return tok


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def ficha_sem_conta(db: Session, email: str):
    """A ficha com esse e-mail que ainda não tem conta. None se não houver ou se houver mais de uma (ambíguo:
    a recepção precisa corrigir o cadastro)."""
    alu = tabela("alunos")
    linhas = db.execute(select(alu.c.id, alu.c.nome, alu.c.email).where(
        func.lower(alu.c.email) == email, alu.c.usuario_id.is_(None)).limit(2)).all()
    if len(linhas) > 1:
        log.warning("primeiro acesso: mais de uma ficha sem conta com o mesmo e-mail (ids %s)", [l.id for l in linhas])
        return None
    return linhas[0] if linhas else None


def gerar_link(db: Session, aluno_id: int) -> str:
    tok = _tokens()
    agora = datetime.now(timezone.utc)
    db.execute(update(tok).where(tok.c.aluno_id == aluno_id, tok.c.usado_em.is_(None)).values(usado_em=agora))
    token = secrets.token_urlsafe(32)
    db.execute(insert(tok).values(aluno_id=aluno_id, token_hash=_hash(token), expira_em=agora + VALIDADE))
    db.commit()
    return f"{FRONTEND_URL.rstrip('/')}/criar-senha?token={token}"


def enviar(email: str) -> None:
    """Roda em segundo plano, depois da resposta (sessão própria do banco)."""
    email = email.strip().lower()
    try:
        with SessionLocal() as db:
            contas = recuperacao.usuarios_por_email(db, email)
            if contas:  # já tem conta (ex.: criada pelo administrador com senha provisória): define a senha
                u = contas[0]
                link = recuperacao.gerar_link(db, u, "email")
                enviar_email(u.email, "UniFit: defina sua senha",
                             f"Olá, {u.nome.split()[0]}!\n\nVocê já tem uma conta no UniFit com este e-mail. Para "
                             f"definir sua senha, acesse:\n{link}\n\nO link vale por 30 minutos e só pode ser usado "
                             "uma vez. Se você não pediu, ignore este e-mail.")
                return
            ficha = ficha_sem_conta(db, email)
            if ficha is None:
                return  # sem ficha com esse e-mail: nada é enviado (a resposta da API é a mesma)
            link = gerar_link(db, ficha.id)
            enviar_email(ficha.email.strip(), "UniFit: crie sua senha de acesso",
                         f"Olá, {ficha.nome.split()[0]}!\n\nSeu cadastro na academia já está pronto. Para criar sua "
                         f"senha e entrar no app UniFit, acesse:\n{link}\n\nO link vale por 24 horas e só pode ser "
                         "usado uma vez. Se você não pediu, ignore este e-mail.")
    except Exception:
        log.exception("falha ao enviar o link de primeiro acesso")


def criar_senha(db: Session, token: str, senha: str):
    """Valida o link e cria a conta de aluno ligada à ficha. Devolve o usuário criado."""
    tok, alu = _tokens(), tabela("alunos")
    agora = datetime.now(timezone.utc)
    invalido = HTTPException(status.HTTP_400_BAD_REQUEST,
                             "Link inválido ou expirado. Peça um novo em “Primeiro acesso”, na tela de login.")
    # marca como usado no mesmo UPDATE que valida: dois cliques não criam duas contas
    linha = db.execute(update(tok).where(tok.c.token_hash == _hash(token), tok.c.usado_em.is_(None),
                                         tok.c.expira_em > agora)
                       .values(usado_em=agora).returning(tok.c.aluno_id)).first()
    if not linha:
        db.rollback()
        raise invalido
    ficha = db.execute(select(alu.c.id, alu.c.nome, alu.c.email, alu.c.usuario_id)
                       .where(alu.c.id == linha.aluno_id)).first()
    if ficha is None or not ficha.email:
        db.rollback()
        raise invalido
    if ficha.usuario_id is not None:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Este cadastro já tem uma conta. Entre com seu e-mail ou use “Esqueci a senha”.")
    try:
        # e-mail já usado por outra conta: criar_usuario recusa com 409
        u = criar_usuario(db, ficha.nome, ficha.email, senha, "aluno", ficha_id=ficha.id, commit=False)
        db.commit()
    except IntegrityError:  # outra requisição ligou a ficha no mesmo instante
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Este cadastro já tem uma conta. Entre com seu e-mail ou use “Esqueci a senha”.")
    except HTTPException:
        db.rollback()
        raise
    db.refresh(u)
    return u
