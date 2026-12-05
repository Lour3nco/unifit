"""Mensagens de validação em português, dizendo qual campo está errado (B16, Sprint 09).

O FastAPI responde 422 com as mensagens do Pydantic em inglês ("String should have at least 8 characters") e a
tela só conseguia mostrar "Dados inválidos". A resposta continua com "detail" (a lista original, para quem já
integra pela API) e ganha "mensagem": o primeiro problema, pronto para mostrar ao usuário.
"""
from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

ROTULOS = {
    "email": "E-mail", "novo_email": "Novo e-mail", "senha": "Senha", "senha_atual": "Senha atual",
    "nova_senha": "Nova senha", "nome": "Nome", "cpf": "CPF", "telefone": "Telefone",
    "data_nascimento": "Data de nascimento", "altura_cm": "Altura (cm)", "peso_kg": "Peso (kg)",
    "valor": "Valor", "duracao_dias": "Duração (dias)", "plano_id": "Plano", "aluno_id": "Aluno",
    "perfil": "Perfil", "capacidade": "Capacidade", "dia_semana": "Dia da semana", "hora_inicio": "Hora de início",
    "hora_fim": "Hora de término", "series": "Séries", "repeticoes": "Repetições", "carga_kg": "Carga (kg)",
    "descanso_seg": "Descanso (s)", "itens": "Exercícios", "data": "Data", "codigo": "Código",
    "expira_em": "Data de expiração", "token": "Link", "status": "Situação", "forma": "Forma de pagamento",
}


def _numero(valor) -> str:
    """50.0 -> "50"; 0.5 -> "0,5" (como o usuário escreve)."""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).replace(".", ",")


def _texto_do_erro(erro: dict) -> str:
    tipo = erro.get("type", "")
    ctx = {k: _numero(v) if isinstance(v, (int, float)) else v for k, v in (erro.get("ctx") or {}).items()}
    if tipo == "value_error" and "email" in str(erro.get("msg", "")).lower():
        return "formato de e-mail inválido."
    if tipo == "value_error":  # nossos validadores já escrevem a frase inteira ("CPF inválido.")
        return str(erro.get("msg", "")).removeprefix("Value error, ")
    textos = {
        "missing": "campo obrigatório.",
        "string_too_short": f"precisa ter pelo menos {ctx.get('min_length')} caractere(s).",
        "string_too_long": f"pode ter no máximo {ctx.get('max_length')} caracteres.",
        "too_short": f"informe pelo menos {ctx.get('min_length')}.",
        "too_long": f"no máximo {ctx.get('max_length')}.",
        "greater_than": f"precisa ser maior que {ctx.get('gt')}.",
        "greater_than_equal": f"precisa ser no mínimo {ctx.get('ge')}.",
        "less_than": f"precisa ser menor que {ctx.get('lt')}.",
        "less_than_equal": f"pode ser no máximo {ctx.get('le')}.",
        "int_parsing": "precisa ser um número inteiro.", "int_from_float": "precisa ser um número inteiro.",
        "float_parsing": "precisa ser um número.", "bool_parsing": "precisa ser sim ou não.",
        "date_parsing": "data inválida.", "date_from_datetime_parsing": "data inválida.",
        "time_parsing": "horário inválido.", "literal_error": "opção inválida.", "enum": "opção inválida.",
        "string_type": "precisa ser um texto.", "json_invalid": "o corpo da requisição não é um JSON válido.",
    }
    return textos.get(tipo, "valor inválido.")


def _rotulo(local: tuple) -> str | None:
    campos = [p for p in local if isinstance(p, str) and p not in ("body", "query", "path", "header")]
    if not campos:
        return None
    campo = campos[-1]
    return ROTULOS.get(campo, campo.replace("_", " ").capitalize())


def mensagem(erros: list[dict]) -> str:
    if not erros:
        return "Dados inválidos."
    primeiro = erros[0]
    texto = _texto_do_erro(primeiro)
    rotulo = _rotulo(tuple(primeiro.get("loc", ())))
    # erro do modelo inteiro (ex.: "Informe o e-mail ou o telefone."): a frase já explica sozinha
    return f"{rotulo}: {texto}" if rotulo and primeiro.get("type") != "value_error" else texto[:1].upper() + texto[1:]


async def responder_validacao(_request: Request, exc: RequestValidationError) -> JSONResponse:
    erros = exc.errors()
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(erros), "mensagem": mensagem(erros)})
