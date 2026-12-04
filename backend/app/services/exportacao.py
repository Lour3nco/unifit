"""Exportação de listas em CSV (alunos e financeiro), aberta direto no Excel em português.

Feita no servidor: com a paginação, a tela só tem a página atual, e a exportação precisa da lista filtrada inteira.
"""
import csv
import io
import re
from datetime import date, datetime

from fastapi import Response

# S8 (injeção de fórmula): célula que começa com = + - @ vira fórmula no Excel. O nome é digitado pelo próprio aluno
# no cadastro público, então "=HYPERLINK(...)" viraria um link malicioso. O apóstrofo faz o Excel ler como texto.
# Números e telefones (+55 11 9...) ficam como estão.
_PARECE_FORMULA = re.compile(r"^[=+\-@\t\r]")
_SO_NUMERO = re.compile(r"^[+-]?[\d\s().,-]+$")


def celula_segura(valor) -> str:
    texto = "" if valor is None else str(valor)
    return f"'{texto}" if _PARECE_FORMULA.match(texto) and not _SO_NUMERO.match(texto) else texto


def data_br(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M")
    return valor.strftime("%d/%m/%Y") if isinstance(valor, date) else str(valor)


def moeda_br(valor) -> str:
    return "" if valor is None else f"{float(valor):.2f}".replace(".", ",")


def gerar_csv(cabecalho: list[str], linhas: list[list]) -> str:
    """Separador ";" e marca BOM: o Excel em português abre com acentos e colunas certas."""
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    escritor.writerow(cabecalho)
    escritor.writerows([celula_segura(c) for c in linha] for linha in linhas)
    return "﻿" + saida.getvalue()


def resposta_csv(nome_arquivo: str, cabecalho: list[str], linhas: list[list]) -> Response:
    return Response(gerar_csv(cabecalho, linhas), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'})
