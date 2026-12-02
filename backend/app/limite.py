"""Limites de tentativas (login errado, pedidos de link, cadastros), guardados no banco.

Cada tentativa vira uma linha em limite_eventos (migração 013) e a contagem olha uma janela deslizante de 15 minutos.
No banco, o limite vale para todos os processos e servidores e não zera quando o backend reinicia (antes ficava na
memória: um reinício liberava quem estava bloqueado). A rotina do backend apaga os eventos que saíram da janela.
"""
import math
import os
from datetime import timedelta

from sqlalchemy import delete, func, insert, select

from .database import engine
from .reflexao import tabela

JANELA = timedelta(minutes=15)
MAX_POR_EMAIL = int(os.getenv("LOGIN_MAX_POR_EMAIL", "5"))  # protege uma conta específica
MAX_POR_IP = int(os.getenv("LOGIN_MAX_POR_IP", "20"))       # protege contra quem testa várias contas
MAX_ENVIOS_POR_DESTINO = 3   # links (senha, primeiro acesso, troca de e-mail) para o mesmo destino em 15 min
MAX_ENVIOS_POR_IP = 10       # contra quem usa essas rotas para disparar e-mail/SMS em massa
MAX_CADASTROS_POR_IP = int(os.getenv("CADASTRO_MAX_POR_IP", "10"))  # contas novas por IP em 15 min (S7)


def _eventos():
    eventos = tabela("limite_eventos")
    if eventos is None:  # sem isso o erro do SQLAlchemy não diz o que fazer
        raise RuntimeError("tabela limite_eventos não existe: rode banco/013_limites_e_auditoria.sql e reinicie o backend")
    return eventos


def _na_janela(conn, chaves: list[str]) -> dict[str, tuple[int, float]]:
    """Por chave: (tentativas na janela, segundos até a mais antiga sair da janela). O relógio é o do banco."""
    ev = _eventos()
    linhas = conn.execute(
        select(ev.c.chave, func.count(),
               func.extract("epoch", func.min(ev.c.criado_em) + JANELA - func.now()))
        .where(ev.c.chave.in_(chaves), ev.c.criado_em > func.now() - JANELA)
        .group_by(ev.c.chave)).all()
    return {chave: (total, float(segundos)) for chave, total, segundos in linhas}


def _registrar(conn, chaves: list[str]) -> None:
    conn.execute(insert(_eventos()), [{"chave": c} for c in chaves])


# ---- login ----

def _limites_login(email: str, ip: str) -> dict[str, int]:
    return {f"login:email:{email}": MAX_POR_EMAIL, f"login:ip:{ip}": MAX_POR_IP}


def segundos_bloqueado(email: str, ip: str) -> int:
    """0 se pode tentar; senão, quantos segundos faltam para liberar."""
    limites = _limites_login(email, ip)
    with engine.connect() as conn:
        na_janela = _na_janela(conn, list(limites))
    espera = max((segundos for chave, (total, segundos) in na_janela.items() if total >= limites[chave]), default=0)
    return max(math.ceil(espera), 1) if espera > 0 else 0


def registrar_falha(email: str, ip: str) -> None:
    with engine.begin() as conn:
        _registrar(conn, list(_limites_login(email, ip)))


def registrar_sucesso(email: str) -> None:
    """Login certo zera as falhas daquele e-mail (as do IP continuam valendo)."""
    with engine.begin() as conn:
        conn.execute(delete(_eventos()).where(_eventos().c.chave == f"login:email:{email}"))


# ---- pedidos que disparam e-mail/SMS e cadastros ----

def _permitir(limites: dict[str, int]) -> bool:
    """Conta um pedido em cada chave; False (e não conta nada) se alguma já chegou no máximo da janela.
    A trava por chave (advisory lock) impede que dois pedidos simultâneos passem juntos do limite."""
    with engine.begin() as conn:
        for chave in sorted(limites):  # sempre na mesma ordem: duas transações não se travam mutuamente
            conn.execute(select(func.pg_advisory_xact_lock(func.hashtext(chave))))
        na_janela = _na_janela(conn, list(limites))
        if any(na_janela.get(chave, (0, 0))[0] >= maximo for chave, maximo in limites.items()):
            return False
        _registrar(conn, list(limites))
    return True


def envio_permitido(destino: str, ip: str) -> bool:
    """Conta um pedido de link (troca de senha, primeiro acesso, troca de e-mail); False se o destino ou o IP
    passou do limite."""
    return _permitir({f"envio:destino:{destino}": MAX_ENVIOS_POR_DESTINO, f"envio:ip:{ip}": MAX_ENVIOS_POR_IP})


def cadastro_permitido(ip: str) -> bool:
    """Cadastro público (aluno e pedido de acesso da equipe): sem limite, dá para criar contas em massa
    (cada uma custa um bcrypt no servidor) e varrer quais CPFs/e-mails já existem pelas mensagens de 409."""
    return _permitir({f"cadastro:ip:{ip}": MAX_CADASTROS_POR_IP})


def apagar_vencidos() -> int:
    """Remove os eventos que já saíram da janela (chamado pela rotina periódica). Devolve quantos apagou."""
    ev = _eventos()
    with engine.begin() as conn:
        return conn.execute(delete(ev).where(ev.c.criado_em <= func.now() - JANELA)).rowcount


# ---- IP do cliente (S1/S2) ----
# Proxies da própria máquina: o Vite em desenvolvimento (que também recebe o túnel do cloudflared) chega ao
# backend como 127.0.0.1, ::1 ou ::ffff:127.0.0.1. Outros proxies confiáveis: variável PROXIES_CONFIAVEIS.
_LOOPBACK = {"127.0.0.1", "::1", "::ffff:127.0.0.1", "localhost"}
PROXIES_CONFIAVEIS = _LOOPBACK | {h.strip() for h in os.getenv("PROXIES_CONFIAVEIS", "").split(",") if h.strip()}


def ip_do_cliente(request) -> str:
    """IP de quem fez o pedido, para os limites de tentativas.

    Cada proxy ACRESCENTA no fim do X-Forwarded-For o IP de quem falou com ele; o começo da lista é escrito
    pelo próprio cliente e não vale nada. Por isso a lista é lida de trás para frente, pulando os proxies
    confiáveis: o primeiro IP que sobra é o último que um proxy nosso viu, e o cliente não consegue forjar.
    O cabeçalho só é considerado se quem falou com o backend for um proxy confiável.
    """
    par = request.client.host if request.client else "?"
    if par not in PROXIES_CONFIAVEIS:
        return par
    for ip in reversed([h.strip() for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()]):
        if ip not in PROXIES_CONFIAVEIS:
            return ip
    return par
