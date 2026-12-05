"""Gera docs/api.md, a referência da API, a partir do próprio código (rotas, permissões e modelos).

    python gerar_doc_api.py

Rode de novo sempre que mudar uma rota ou um modelo; tests/test_doc_api.py falha se o arquivo ficar desatualizado.
O texto de introdução (autenticação, erros, exemplos) fica em INTRODUCAO; o resto sai do esquema OpenAPI.
"""
# pyright: reportMissingImports=false
import importlib
import unicodedata
import json
import pkgutil
from pathlib import Path

from fastapi.routing import APIRoute

from app import routers
from app.main import app

DESTINO = Path(__file__).resolve().parent.parent / "docs" / "api.md"
PERFIS = ("administrador", "recepcao", "instrutor", "aluno")
METODOS_ORDEM = ("GET", "POST", "PUT", "PATCH", "DELETE")

INTRODUCAO = """# API do UniFit

Referência de todas as rotas da API REST do UniFit. **Gerado por `backend/gerar_doc_api.py`: não edite à mão**
(um teste falha se este arquivo ficar diferente do código).

Com o backend rodando, a mesma referência fica interativa em `/docs` (Swagger, dá para testar as rotas) e `/redoc`.

## Endereço

| Ambiente | Endereço base |
|---|---|
| Desenvolvimento | `http://localhost:8000` (ou `http://localhost:5173/api`, pelo Vite) |
| Produção (Docker) | `http://<servidor>:8080/api` (nginx) |

Todas as rotas recebem e devolvem JSON (`Content-Type: application/json`), exceto o envio de arquivos
(`multipart/form-data`: foto do perfil e vídeo da postura) e as exportações em CSV.

## Autenticação

São três formas de se identificar:

| Forma | Como enviar | Para quem |
|---|---|---|
| Token de sessão (JWT) | cabeçalho `Authorization: Bearer <token>` | as telas do sistema |
| Chave de API | cabeçalho `X-API-Key: <chave>` | integrações (criada em Meu perfil → Chaves de API) |
| Nenhuma | — | rotas públicas: login, cadastro, recuperação de senha, planos à venda, `/saude` |

**Login:**

```bash
curl -X POST http://localhost:8000/auth/login \\
  -H "Content-Type: application/json" \\
  -d '{"email": "ana@exemplo.com", "senha": "minha-senha-forte", "acesso": "equipe", "manter_conectado": false}'
```

```json
{"access_token": "eyJhbGciOi...", "token_type": "bearer",
 "usuario": {"id": 1, "nome": "Ana", "email": "ana@exemplo.com", "perfil": "administrador", "foto_versao": null}}
```

Se a conta tem verificação em duas etapas, a resposta é `{"requer_2fa": true, "desafio": "..."}`: envie o desafio e
o código de 6 dígitos do aplicativo para `POST /auth/login/2fa` e receba o token. O token vale 60 minutos (7 dias com
"manter conectado"; os dois prazos mudam no `.env`). `POST /auth/sair` o invalida na hora; trocar a senha
invalida todos.

**Usando o token:**

```bash
curl http://localhost:8000/alunos?busca=Carla -H "Authorization: Bearer eyJhbGciOi..."
```

Cada rota abaixo diz **quem pode** usá-la. O perfil vale o que está no banco, não o que vem escrito no token.

## Erros

O corpo de erro traz `detail` com a explicação em português (no 422, veja `mensagem`).

| Status | Quando | Exemplo de `detail` |
|---|---|---|
| 400 | regra de negócio | "Esta aula já aconteceu." |
| 401 | sem login, token vencido ou encerrado | "Sessão expirada. Entre novamente." |
| 403 | perfil sem permissão | "Seu perfil não tem acesso a esta função." |
| 404 | registro não existe | "Aluno não encontrado." |
| 409 | duplicado ou estado que não permite | "Já existe um plano com este nome." |
| 422 | dado inválido | `detail` é a lista do Pydantic; `mensagem` traz a frase pronta: "Senha: precisa ter pelo menos 8 caractere(s)." |
| 429 | tentativas demais (login, código do 2FA) | "Muitas tentativas de login. Tente de novo em 5 minuto(s)." |

## Listas paginadas

As listas grandes aceitam `pagina` (começa em 1) e `por_pagina`, e respondem
`{"itens": [...], "total": 120, "pagina": 1, "por_pagina": 20}`.
"""


def _rotas_da_api() -> list[APIRoute]:
    """Rotas de cada módulo de app/routers (já com prefixo e dependências do router) e as do próprio app.
    Desde o FastAPI 0.16x, app.routes guarda os routers incluídos embrulhados e não lista as rotas deles."""
    modulos = (importlib.import_module(f"app.routers.{m.name}") for m in pkgutil.iter_modules(routers.__path__))
    rotas = [r for modulo in modulos for r in getattr(modulo, "router", None).routes if isinstance(r, APIRoute)]
    return rotas + [r for r in app.routes if isinstance(r, APIRoute)]


def _nome_legivel(rota: APIRoute) -> str:
    if rota.summary:
        return rota.summary
    if rota.description:  # docstring: o primeiro parágrafo, sem o ponto final (a frase continua na doc)
        paragrafo = rota.description.strip().split("\n\n")[0]
        return " ".join(linha.strip() for linha in paragrafo.splitlines()).rstrip(".")
    return rota.name.replace("_", " ").capitalize()


def _dependencias(dependant):
    for dep in dependant.dependencies:
        yield dep.call
        yield from _dependencias(dep)


def _quem_pode(rota: APIRoute) -> str:
    """Lê as dependências da rota: exige_perfis guarda os perfis no fechamento da função."""
    chamadas = list(_dependencias(rota.dependant))
    for chamada in chamadas:
        for celula in getattr(chamada, "__closure__", None) or ():
            perfis = celula.cell_contents
            if isinstance(perfis, tuple) and perfis and all(p in PERFIS for p in perfis):
                return ", ".join(perfis)
    nomes = {getattr(c, "__name__", "") for c in chamadas}
    if "sessao_atual" in nomes and "usuario_atual" not in nomes:
        return "qualquer perfil (só token de sessão)"
    if "usuario_atual" in nomes:
        return "qualquer perfil"
    return "público (sem login)"


def _resolver(esquema: dict, componentes: dict) -> dict:
    if "$ref" in esquema:
        return componentes[esquema["$ref"].rsplit("/", 1)[-1]]
    return esquema


def _tipo(esquema: dict) -> str:
    if "$ref" in esquema:
        nome = esquema["$ref"].rsplit("/", 1)[-1]
        return f"[{nome}](#{nome.lower()})"
    if "anyOf" in esquema:
        return " ou ".join(_tipo(e) for e in esquema["anyOf"])
    if "const" in esquema:
        return f"`{json.dumps(esquema['const'], ensure_ascii=False)}`"
    if "enum" in esquema:
        return " \\| ".join(f"`{v}`" for v in esquema["enum"])
    tipo = esquema.get("type", "qualquer")
    if tipo == "array":
        return f"lista de {_tipo(esquema.get('items', {}))}"
    nomes = {"string": "texto", "integer": "inteiro", "number": "número", "boolean": "sim/não", "null": "nulo",
             "object": "objeto"}
    formatos = {"date": "data (AAAA-MM-DD)", "time": "hora (HH:MM)", "date-time": "data e hora (ISO 8601)",
                "email": "e-mail", "binary": "arquivo"}
    return formatos.get(esquema.get("format"), nomes.get(tipo, tipo))


def _numero(valor) -> str:
    """3650.0 -> "3650"; 0.5 -> "0,5"."""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).replace(".", ",")


def _ancora(titulo: str) -> str:
    """Âncora que o GitHub gera para um título: minúsculas, sem pontuação, espaços viram hífen."""
    return "".join(c for c in titulo.lower().replace(" ", "-") if c.isalnum() or c in "-_")


def _ordem_alfabetica(texto: str) -> str:
    return unicodedata.normalize("NFD", texto.lower()).encode("ascii", "ignore").decode()


def _titulo_do_grupo(tag: str) -> str:
    return tag[:1].upper() + tag[1:]


def _regras(esquema: dict) -> str:
    partes = []
    for opcao in esquema.get("anyOf", [esquema]):
        for chave, rotulo in (("minLength", "mín. {} caracteres"), ("maxLength", "máx. {} caracteres"),
                              ("minimum", "≥ {}"), ("exclusiveMinimum", "> {}"), ("maximum", "≤ {}"),
                              ("exclusiveMaximum", "< {}"), ("minItems", "ao menos {} item(ns)")):
            if chave in opcao:
                partes.append(rotulo.format(_numero(opcao[chave])))
    if "default" in esquema and esquema["default"] is not None:
        partes.append(f"padrão `{json.dumps(esquema['default'], ensure_ascii=False)}`")
    return ", ".join(partes)


def _celula(texto: str) -> str:
    return texto.replace("|", "\\|").replace("\n", " ") if texto else ""


def _parametros(operacao: dict) -> list[str]:
    params = operacao.get("parameters", [])
    if not params:
        return []
    linhas = ["", "| Parâmetro | Onde | Tipo | Obrigatório | Regras |", "|---|---|---|---|---|"]
    onde = {"path": "caminho", "query": "consulta", "header": "cabeçalho"}
    for p in params:
        esquema = p.get("schema", {})
        linhas.append(f"| `{p['name']}` | {onde.get(p['in'], p['in'])} | {_tipo(esquema)} | "
                      f"{'sim' if p.get('required') else 'não'} | {_celula(_regras(esquema))} |")
    return linhas


def _corpo(operacao: dict, componentes: dict) -> list[str]:
    conteudo = operacao.get("requestBody", {}).get("content", {})
    if not conteudo:
        return []
    tipo_midia, info = next(iter(conteudo.items()))
    esquema = info.get("schema", {})
    nome = esquema["$ref"].rsplit("/", 1)[-1] if "$ref" in esquema else None
    if tipo_midia == "application/json" and nome:
        return ["", f"**Corpo** (JSON): [{nome}](#{nome.lower()})"]
    campos = _resolver(esquema, componentes).get("properties", {})
    return ["", f"**Corpo** (`{tipo_midia}`): " + ", ".join(f"`{c}` ({_tipo(e)})" for c, e in campos.items())]


def _resposta(operacao: dict) -> str:
    for status, info in sorted(operacao.get("responses", {}).items()):
        if status.startswith("2"):
            esquema = info.get("content", {}).get("application/json", {}).get("schema")
            if status == "204" or not esquema:
                return f"{status}, sem corpo" if status == "204" else status
            return f"{status}, {_tipo(esquema)}" if esquema.get("type") or "$ref" in esquema else status
    return "—"


def _secao_modelos(componentes: dict) -> list[str]:
    linhas = ["", "## Modelos", "", "Campos dos corpos enviados e das respostas.", ""]
    for nome in sorted(componentes):
        if nome in ("HTTPValidationError", "ValidationError"):
            continue
        esquema = componentes[nome]
        obrigatorios = set(esquema.get("required", []))
        linhas += [f"### {nome}", ""]
        campos = esquema.get("properties", {})
        if not campos:
            linhas += [_tipo(esquema), ""]
            continue
        linhas += ["| Campo | Tipo | Obrigatório | Regras |", "|---|---|---|---|"]
        for campo, e in campos.items():
            linhas.append(f"| `{campo}` | {_tipo(e)} | {'sim' if campo in obrigatorios else 'não'} | "
                          f"{_celula(_regras(e))} |")
        linhas.append("")
    return linhas


def gerar() -> str:
    esquema = app.openapi()
    componentes = esquema.get("components", {}).get("schemas", {})
    rotas = {(r.path, m): r for r in _rotas_da_api() for m in r.methods}

    por_grupo: dict[str, list[tuple[str, str]]] = {}
    for caminho, operacoes in esquema["paths"].items():
        for metodo, operacao in operacoes.items():
            grupo = (operacao.get("tags") or ["sistema"])[0]
            por_grupo.setdefault(grupo, []).append((caminho, metodo.upper()))

    linhas = [INTRODUCAO.rstrip(), "", "## Rotas", ""]
    total = sum(len(v) for v in por_grupo.values())
    linhas += [f"{total} rotas em {len(por_grupo)} grupos:", ""]
    linhas += [f"- [{_titulo_do_grupo(g)}](#{_ancora(_titulo_do_grupo(g))}) ({len(v)})"
               for g, v in sorted(por_grupo.items(), key=lambda x: _ordem_alfabetica(x[0]))]

    for grupo, itens in sorted(por_grupo.items(), key=lambda x: _ordem_alfabetica(x[0])):
        linhas += ["", f"### {_titulo_do_grupo(grupo)}", "",
                   "| Método | Rota | O que faz | Quem pode |", "|---|---|---|---|"]
        itens.sort(key=lambda x: (x[0], METODOS_ORDEM.index(x[1]) if x[1] in METODOS_ORDEM else 9))
        for caminho, metodo in itens:
            rota = rotas[(caminho, metodo)]
            linhas.append(f"| {metodo} | `{caminho}` | {_celula(_nome_legivel(rota))} | {_quem_pode(rota)} |")
        for caminho, metodo in itens:
            operacao = esquema["paths"][caminho][metodo.lower()]
            linhas += ["", f"#### {metodo} `{caminho}`", "",
                       f"{_celula(_nome_legivel(rotas[(caminho, metodo)]))}. "
                       f"**Quem pode:** {_quem_pode(rotas[(caminho, metodo)])}. **Resposta:** {_resposta(operacao)}."]
            linhas += _parametros(operacao)
            linhas += _corpo(operacao, componentes)

    linhas += _secao_modelos(componentes)
    return "\n".join(linhas).rstrip() + "\n"


if __name__ == "__main__":
    DESTINO.write_text(gerar(), encoding="utf-8")
    print(f"Gerado {DESTINO}")
