# pyright: reportMissingImports=false
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import CORS_ORIGINS, DOCS_ATIVO, VERSAO
from .database import DB_SCHEMA, get_db
from .prefixo_proxy import PrefixoDoProxy
from .routers import (aluno, auditoria, auth, aulas, chaves, dashboard, financeiro, gestao_alunos, perfil, planos,
                      postura, recepcao, relatorios, treinos, usuarios)
from .services import rotinas
from .validacao import responder_validacao

log = logging.getLogger("unifit")


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    try:
        await asyncio.to_thread(postura.marcar_interrompidas)
    except Exception:
        log.exception("não consegui marcar as análises de postura interrompidas")
    tarefa = asyncio.create_task(rotinas.ciclo())  # renovação de matrículas e atrasados
    yield
    tarefa.cancel()
    postura.fila.shutdown(wait=False, cancel_futures=True)


# S6: com DOCS_ATIVO=false, /docs, /redoc e /openapi.json somem (o mapa completo da API fica fora do ar)
_docs = {} if DOCS_ATIVO else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(title="UniFit API", version=VERSAO, lifespan=ciclo_de_vida, **_docs)

app.add_exception_handler(RequestValidationError, responder_validacao)  # 422 em português, com o campo
app.add_middleware(PrefixoDoProxy)  # /api atrás do Vite/nginx: Swagger e openapi.json com os endereços certos
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Authorization", "Content-Type", "X-API-Key"])

CABECALHOS_SEGURANCA = {  # S5
    "X-Content-Type-Options": "nosniff",           # o navegador não "adivinha" o tipo (JSON não vira HTML/script)
    "X-Frame-Options": "DENY",                      # ninguém embute a API num iframe (clickjacking)
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",                    # dados pessoais/financeiros não ficam em cache de proxy/navegador
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}
_PAGINAS_DOCS = ("/docs", "/redoc")  # o Swagger carrega scripts de CDN: a CSP acima o quebraria


@app.middleware("http")
async def cabecalhos_seguranca(request: Request, chamar_proximo):
    resposta = await chamar_proximo(request)
    for nome, valor in CABECALHOS_SEGURANCA.items():
        if nome == "Content-Security-Policy" and request.url.path.startswith(_PAGINAS_DOCS):
            continue
        resposta.headers.setdefault(nome, valor)
    return resposta
app.include_router(auth.router)
app.include_router(usuarios.router)
app.include_router(aluno.router)
app.include_router(dashboard.router)
for r in (gestao_alunos, planos, financeiro, recepcao, treinos, postura, relatorios, chaves, aulas, perfil, auditoria):
    app.include_router(r.router)


@app.get("/saude", tags=["sistema"])
def saude(db: Session = Depends(get_db)):
    db.execute(text("select 1"))  # falha com 500 se o banco estiver inacessível
    return {"status": "ok", "versao": VERSAO, "schema": DB_SCHEMA}