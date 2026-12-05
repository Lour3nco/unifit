import hmac
import math
from datetime import timedelta

import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import limite
from ..database import get_db
from ..deps import Sessao, sessao_atual, usuario_atual
from ..models import Usuario
from ..perfis import normalizar_perfil
from ..schemas import (CadastroAlunoIn, CadastroEquipeIn, DesafioDoisFatoresOut, EsqueciSenhaIn, LoginDoisFatoresIn,
                       LoginIn, PrimeiroAcessoIn, RedefinirSenhaIn, TokenConfirmacaoIn, TokenOut, UsuarioOut)
from ..security import (HASH_FICTICIO, SESSAO_LONGA, SESSAO_PADRAO, criar_desafio_2fa, criar_token, ler_desafio_2fa,
                        verificar_senha, versao_senha)
from ..services.academia import criar_matricula, exige_plano_ativo, matricula_vigente, planos_ativos
from ..services import perfil as perfil_svc
from ..services import primeiro_acesso
from ..services import dois_fatores, recuperacao, sessoes
from ..services.alunos import aluno_do_usuario, ficha_para_cadastro
from ..services.notificacoes import telefone_e164
from ..services.usuarios import criar_usuario

router = APIRouter(prefix="/auth", tags=["autenticação"])


def _out(u: Usuario) -> UsuarioOut:
    return UsuarioOut(id=u.id, nome=u.nome, email=u.email, perfil=normalizar_perfil(u.perfil),
                      foto_versao=perfil_svc.versao_foto(u))


def _token(u: Usuario, validade: timedelta = SESSAO_PADRAO) -> TokenOut:
    out = _out(u)
    return TokenOut(access_token=criar_token(u.id, out.perfil, u.senha_hash, validade), usuario=out)


@router.post("/login", response_model=TokenOut | DesafioDoisFatoresOut)  # RF01
def login(dados: LoginIn, request: Request, db: Session = Depends(get_db)):
    email, ip = dados.email.lower(), limite.ip_do_cliente(request)
    espera = limite.segundos_bloqueado(email, ip)
    if espera:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"Muitas tentativas de login. Tente de novo em {math.ceil(espera / 60)} minuto(s).",
                            headers={"Retry-After": str(espera)})
    u = db.scalar(select(Usuario).where(func.lower(Usuario.email) == email))
    # e-mail inexistente também passa pelo bcrypt: o tempo de resposta não revela quais e-mails existem
    if not verificar_senha(dados.senha, u.senha_hash if u else HASH_FICTICIO) or not u:
        limite.registrar_falha(email, ip)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")
    if not u.totp_ativo:  # com 2FA, zera só depois do código: senha certa não pode zerar os códigos errados
        limite.registrar_sucesso(email)
    if not u.ativo:  # só informa depois da senha certa
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "Sua conta está inativa ou aguardando aprovação do administrador.")
    eh_aluno = normalizar_perfil(u.perfil) == "aluno"
    if dados.acesso == "equipe" and eh_aluno:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Esta conta é de aluno. Use a aba “Aluno” para entrar.")
    if dados.acesso == "aluno" and not eh_aluno:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Esta conta é da equipe. Use a aba “Equipe” para entrar.")
    if u.totp_ativo:  # a senha certa ainda não abre a sessão: falta o código do aplicativo
        return DesafioDoisFatoresOut(desafio=criar_desafio_2fa(u.id, u.senha_hash, dados.manter_conectado))
    return _token(u, _validade(dados.manter_conectado))


def _validade(manter_conectado: bool) -> timedelta:
    return SESSAO_LONGA if manter_conectado else SESSAO_PADRAO


@router.post("/login/2fa", response_model=TokenOut)
def login_dois_fatores(dados: LoginDoisFatoresIn, request: Request, db: Session = Depends(get_db)):
    """Segunda etapa do login: o desafio (prova da senha certa, 5 minutos) mais o código de 6 dígitos."""
    try:
        desafio = ler_desafio_2fa(dados.desafio)
        u = db.get(Usuario, int(desafio["sub"]))
    except (jwt.PyJWTError, TypeError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "O tempo para digitar o código acabou. Entre de novo.")
    # conta desativada, senha trocada ou 2FA desligado nesse meio-tempo: começa de novo
    if (not u or not u.ativo or not u.totp_ativo
            or not hmac.compare_digest(str(desafio["sv"]), versao_senha(u.senha_hash))):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "O tempo para digitar o código acabou. Entre de novo.")
    dois_fatores.conferir_codigo(db, u, dados.codigo, limite.ip_do_cliente(request))
    db.commit()
    limite.registrar_sucesso(u.email.lower())
    return _token(u, _validade(bool(desafio.get("lembrar"))))


@router.post("/sair", status_code=status.HTTP_204_NO_CONTENT)
def sair(sessao: Sessao = Depends(sessao_atual), db: Session = Depends(get_db)):
    """Encerra esta sessão no servidor: uma cópia do token (roubada ou esquecida) deixa de valer na hora."""
    sessoes.encerrar(db, sessao.usuario, sessao.token)


@router.post("/sair-de-todos", status_code=status.HTTP_204_NO_CONTENT)
def sair_de_todos(sessao: Sessao = Depends(sessao_atual), db: Session = Depends(get_db)):
    """Encerra as sessões de todos os aparelhos, inclusive esta. As API keys continuam (têm tela própria)."""
    sessoes.encerrar_todas(db, sessao.usuario)


@router.get("/planos")
def planos_publicos(db: Session = Depends(get_db)):
    """Planos à venda, para a tela pública de criar conta."""
    return jsonable_encoder(planos_ativos(db))


def _limitar_cadastro(request: Request) -> None:
    if not limite.cadastro_permitido(limite.ip_do_cliente(request)):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Muitos cadastros feitos desta rede. Tente de novo em alguns minutos.")


@router.post("/cadastro", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def cadastro(dados: CadastroAlunoIn, request: Request, db: Session = Depends(get_db)):
    """Cadastro público: cria perfil 'aluno'. O plano é opcional — sem ele, o aluno escolhe no 1º login.
    Outros perfis só o administrador cria (/usuarios)."""
    _limitar_cadastro(request)
    if dados.plano_id:
        exige_plano_ativo(db, dados.plano_id)  # valida antes de criar a conta
    ficha_id = ficha_para_cadastro(db, dados.email, dados.cpf)  # liga à ficha da recepção só se e-mail E CPF baterem
    # conta, ficha e matrícula na MESMA transação: ou grava tudo, ou nada (sem conta "pela metade")
    try:
        u = criar_usuario(db, dados.nome, dados.email, dados.senha, "aluno", ficha_id=ficha_id, cpf=dados.cpf,
                          commit=False)
        aluno = aluno_do_usuario(db, u)
        if dados.plano_id and aluno and not matricula_vigente(db, aluno["id"]):  # ficha pode já ter plano ativo
            criar_matricula(db, aluno["id"], dados.plano_id, commit=False)
        db.commit()
    except IntegrityError:  # corrida com outro cadastro do mesmo CPF/e-mail
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um cadastro com este e-mail ou CPF.")
    return _token(u)


@router.post("/cadastro-equipe", status_code=status.HTTP_201_CREATED)
def cadastro_equipe(dados: CadastroEquipeIn, request: Request, db: Session = Depends(get_db)):
    """Pedido de acesso da equipe (recepção/instrutor). A conta nasce inativa e só entra
    depois que um administrador aprovar em /usuarios."""
    _limitar_cadastro(request)
    criar_usuario(db, dados.nome, dados.email, dados.senha, dados.perfil, ativo=False)
    return {"mensagem": "Cadastro enviado. Você poderá entrar assim que um administrador aprovar."}


RESPOSTA_ESQUECI = ("Se houver uma conta com esses dados, enviamos um link para trocar a senha. "
                    "Ele vale por 30 minutos.")


@router.post("/esqueci-senha")
def esqueci_senha(dados: EsqueciSenhaIn, request: Request, tarefas: BackgroundTasks):
    """Envia o link de troca por e-mail ou SMS. A resposta é sempre a mesma (não revela se a conta existe)
    e o envio roda depois da resposta, então o tempo também não revela."""
    destino = dados.email.lower() if dados.email else (telefone_e164(dados.telefone) or dados.telefone)
    if not limite.envio_permitido(destino, limite.ip_do_cliente(request)):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Muitos pedidos de troca de senha. Tente de novo em alguns minutos.")
    tarefas.add_task(recuperacao.enviar_link, email=dados.email, telefone=dados.telefone)
    return {"mensagem": RESPOSTA_ESQUECI}


RESPOSTA_PRIMEIRO_ACESSO = ("Se houver um cadastro na academia com esse e-mail, enviamos um link para você criar "
                            "sua senha. Confira também a caixa de spam.")


@router.post("/primeiro-acesso")
def pedir_primeiro_acesso(dados: PrimeiroAcessoIn, request: Request, tarefas: BackgroundTasks):
    """Aluno cadastrado pela recepção/administrador recebe o link para criar a senha. A resposta é sempre a
    mesma e o envio roda depois dela: nem o texto nem o tempo revelam se o e-mail tem cadastro."""
    email = dados.email.lower()
    if not limite.envio_permitido(email, limite.ip_do_cliente(request)):  # mesmo limite do "Esqueci a senha"
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Muitos pedidos para este e-mail. Tente de novo em alguns minutos.")
    tarefas.add_task(primeiro_acesso.enviar, email)
    return {"mensagem": RESPOSTA_PRIMEIRO_ACESSO}


@router.post("/criar-senha", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def criar_senha(dados: RedefinirSenhaIn, db: Session = Depends(get_db)):
    """Link do primeiro acesso: cria a conta de aluno ligada à ficha e já entra logado."""
    return _token(primeiro_acesso.criar_senha(db, dados.token, dados.senha))


@router.post("/redefinir-senha")
def redefinir_senha(dados: RedefinirSenhaIn, db: Session = Depends(get_db)):
    u = recuperacao.redefinir(db, dados.token, dados.senha)
    limite.registrar_sucesso(u.email)  # quem estava bloqueado por errar a senha já pode entrar com a nova
    return {"mensagem": "Senha alterada. Entre com a nova senha."}


@router.post("/confirmar-email")
def confirmar_email(dados: TokenConfirmacaoIn, tarefas: BackgroundTasks, db: Session = Depends(get_db)):
    """Link enviado ao NOVO e-mail (tela "Meu perfil"). Público: pode ser aberto em outro aparelho."""
    u, antigo = perfil_svc.confirmar_troca_email(db, dados.token)
    tarefas.add_task(perfil_svc.aviso_email_trocado, antigo, u.email, u.nome)
    return {"mensagem": f"E-mail confirmado. Agora entre com {u.email}."}


@router.get("/me", response_model=UsuarioOut)
def me(u: Usuario = Depends(usuario_atual)):
    return _out(u)
