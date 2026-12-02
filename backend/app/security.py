import hashlib
import hmac
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import JWT_EXPIRE_LEMBRAR_MINUTES, JWT_EXPIRE_MINUTES, JWT_SECRET

ALGORITHM = "HS256"


def _bytes(senha: str) -> bytes:
    return senha.encode()[:72]  # limite do bcrypt


def hash_senha(senha: str) -> str:  # RNF01
    return bcrypt.hashpw(_bytes(senha), bcrypt.gensalt()).decode()


def verificar_senha(senha: str, hash_: str) -> bool:
    try:
        return bcrypt.checkpw(_bytes(senha), hash_.encode())
    except ValueError:  # hash em formato inválido
        return False


HASH_FICTICIO = hash_senha("conta-inexistente")  # comparado no login quando o e-mail não existe


def versao_senha(senha_hash: str) -> str:
    """Impressão digital da senha atual (S3). Vai no token: quando a senha muda, o hash muda (o bcrypt usa
    sal novo) e todos os tokens emitidos antes deixam de valer. É um HMAC, então não revela nada do hash."""
    return hmac.new(JWT_SECRET.encode(), senha_hash.encode(), hashlib.sha256).hexdigest()[:16]


SESSAO_PADRAO = timedelta(minutes=JWT_EXPIRE_MINUTES)
SESSAO_LONGA = timedelta(minutes=JWT_EXPIRE_LEMBRAR_MINUTES)  # "Manter conectado"


def criar_token(usuario_id: int, perfil: str, senha_hash: str, validade: timedelta = SESSAO_PADRAO) -> str:  # RNF02
    agora = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(usuario_id), "perfil": perfil, "sv": versao_senha(senha_hash), "iat": agora,
                       "exp": agora + validade}, JWT_SECRET, algorithm=ALGORITHM)


def ler_token(token: str) -> dict:
    # algorithms fixo: recusa "alg: none" e troca de algoritmo; exp, sub e sv são obrigatórios
    return jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM], options={"require": ["exp", "sub", "sv"]})
