"""A documentação da API (docs/api.md) é gerada do código: se uma rota ou um modelo mudar sem regerar, este teste
falha. Para corrigir, na pasta backend:  python gerar_doc_api.py"""
import gerar_doc_api
from test_seguranca import PUBLICAS


def test_doc_da_api_esta_atualizada():
    assert gerar_doc_api.DESTINO.read_text(encoding="utf-8") == gerar_doc_api.gerar(), \
        "docs/api.md desatualizado: rode  python gerar_doc_api.py  na pasta backend"


def test_doc_marca_como_publicas_exatamente_as_rotas_abertas():
    """O 'quem pode' sai das dependências de cada rota; confere contra a lista do teste de segurança."""
    publicas = {r.path for r in gerar_doc_api._rotas_da_api() if gerar_doc_api._quem_pode(r) == "público (sem login)"}
    assert publicas == PUBLICAS - {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}
