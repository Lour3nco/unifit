import os

VERSAO = "1.2.0"  # versão do sistema (a do frontend fica em frontend/package.json; mude as duas juntas)

from dotenv import load_dotenv

load_dotenv()

JWT_SECRET = os.environ["JWT_SECRET"]
if len(JWT_SECRET) < 32:  # S9: segredo curto pode ser quebrado por força bruta offline a partir de um token
    raise RuntimeError("JWT_SECRET precisa ter pelo menos 32 caracteres. Gere um com: "
                       "python -c \"import secrets; print(secrets.token_urlsafe(48))\"")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
# "Manter conectado" no login: sessão longa. Trocar a senha encerra também essas sessões (S3).
JWT_EXPIRE_LEMBRAR_MINUTES = int(os.getenv("JWT_EXPIRE_LEMBRAR_MINUTES", str(7 * 24 * 60)))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
FRONTEND_URL = os.getenv("FRONTEND_URL", CORS_ORIGINS[0])  # base dos links enviados por e-mail/SMS
DOCS_ATIVO = os.getenv("DOCS_ATIVO", "true").lower() == "true"  # S6: /docs e /openapi.json (desligue em produção)
