"""Prefixo da API atrás do proxy (Vite em desenvolvimento, nginx em produção).

Pelo proxy a API fica em /api, mas chega aqui sem o prefixo (o proxy o remove). Sem saber dele, o Swagger (/docs)
buscava /openapi.json fora da API e o openapi.json listava as rotas sem /api, então ferramentas como o SoapUI,
importando por http://<pc>:5173/api/openapi.json, chamavam endereços errados. O proxy informa o prefixo no
cabeçalho X-Forwarded-Prefix e ele vira o root_path da requisição: o FastAPI o usa nos links da documentação e em
"servers" do openapi.json. As rotas não mudam, porque o caminho já chega sem o prefixo.

O cabeçalho é aceito de qualquer origem: ele só muda os endereços escritos na resposta de quem o enviou. Mesmo
assim, só um prefixo simples (/letras) é aceito.
"""
import re

PREFIXO_VALIDO = re.compile(rb"/[A-Za-z0-9_-]{1,32}")


class PrefixoDoProxy:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            prefixo = dict(scope.get("headers") or []).get(b"x-forwarded-prefix")
            if prefixo and PREFIXO_VALIDO.fullmatch(prefixo):
                scope = {**scope, "root_path": prefixo.decode()}
        await self.app(scope, receive, send)
