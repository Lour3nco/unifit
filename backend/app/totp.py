"""Códigos de 6 dígitos que mudam a cada 30 segundos (TOTP, RFC 6238), os mesmos do Google Authenticator,
Microsoft Authenticator, Authy etc. Só biblioteca padrão: HMAC-SHA1 sobre o número do intervalo de 30 s."""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote, urlencode

DIGITOS = 6
PASSO_SEG = 30
TOLERANCIA_PASSOS = 1  # aceita o código anterior e o seguinte: relógio do celular um pouco adiantado/atrasado
EMISSOR = "UniFit"


def gerar_segredo() -> str:
    """160 bits aleatórios em base32 (o formato que os aplicativos leem)."""
    return base64.b32encode(secrets.token_bytes(20)).decode()


def passo_atual(agora: float | None = None) -> int:
    return int((time.time() if agora is None else agora) // PASSO_SEG)


def codigo(segredo: str, passo: int) -> str:
    chave = base64.b32decode(segredo, casefold=True)
    resumo = hmac.new(chave, struct.pack(">Q", passo), hashlib.sha1).digest()
    inicio = resumo[-1] & 0x0F  # "truncamento dinâmico" da RFC 4226
    numero = struct.unpack(">I", resumo[inicio:inicio + 4])[0] & 0x7FFFFFFF
    return str(numero % 10 ** DIGITOS).zfill(DIGITOS)


def passo_do_codigo(segredo: str, digitado: str, ultimo_usado: int | None, agora: float | None = None) -> int | None:
    """O intervalo a que o código pertence, ou None se não confere ou já foi usado (não aceita repetir)."""
    digitado = "".join(digitado.split())
    if len(digitado) != DIGITOS or not digitado.isdigit():
        return None
    atual = passo_atual(agora)
    for passo in range(atual - TOLERANCIA_PASSOS, atual + TOLERANCIA_PASSOS + 1):
        if hmac.compare_digest(codigo(segredo, passo), digitado):
            return passo if ultimo_usado is None or passo > ultimo_usado else None
    return None


def uri_de_configuracao(segredo: str, conta: str) -> str:
    """O endereço otpauth:// que vira QR code na tela (o aplicativo lê e cadastra a conta)."""
    rotulo = quote(f"{EMISSOR}:{conta}")
    return f"otpauth://totp/{rotulo}?" + urlencode({"secret": segredo, "issuer": EMISSOR, "digits": DIGITOS,
                                                     "period": PASSO_SEG})
