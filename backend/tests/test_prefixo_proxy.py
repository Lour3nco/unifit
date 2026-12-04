"""A API atrás do proxy em /api: documentação e openapi.json com os endereços certos (SoapUI, Swagger)."""
import pytest

PELO_PROXY = {"X-Forwarded-Prefix": "/api"}


def test_openapi_pelo_proxy_lista_o_servidor_em_api(cliente):
    especificacao = cliente.get("/openapi.json", headers=PELO_PROXY).json()
    assert especificacao["servers"] == [{"url": "/api"}]
    assert "/alunos" in especificacao["paths"]  # as rotas continuam sem o prefixo; o servidor é que leva /api


def test_swagger_pelo_proxy_busca_o_openapi_dentro_de_api(cliente):
    assert "'/api/openapi.json'" in cliente.get("/docs", headers=PELO_PROXY).text


def test_acesso_direto_continua_sem_prefixo(cliente):
    assert "servers" not in cliente.get("/openapi.json").json()
    assert "'/openapi.json'" in cliente.get("/docs").text


def test_rotas_funcionam_com_o_prefixo_informado(cliente):
    r = cliente.get("/saude", headers=PELO_PROXY)
    assert r.status_code == 200 and r.json()["status"] == "ok"


@pytest.mark.parametrize("prefixo", ["https://site-malicioso.example", "/api/../x", "/" + "a" * 40, "api"])
def test_prefixo_estranho_e_ignorado(cliente, prefixo):
    assert "servers" not in cliente.get("/openapi.json", headers={"X-Forwarded-Prefix": prefixo}).json()
