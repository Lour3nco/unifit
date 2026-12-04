"""Paginação no servidor para as listas da equipe (alunos, matrículas, mensalidades e auditoria).

Antes as listas tinham limite fixo (200 alunos, 300 matrículas, 500 mensalidades): acima disso, o resto sumia sem
aviso. Agora cada rota recebe ?pagina=&por_pagina= e devolve também o total, para a tela montar a navegação.
"""
from dataclasses import dataclass

from fastapi import Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

POR_PAGINA_PADRAO = 20
POR_PAGINA_MAX = 100


@dataclass
class Paginacao:
    """Parâmetros de página da URL. Usar como dependência: pagina: Paginacao = Depends()."""
    pagina: int = Query(1, ge=1)
    por_pagina: int = Query(POR_PAGINA_PADRAO, ge=1, le=POR_PAGINA_MAX)


def paginar(db: Session, consulta, paginacao: Paginacao) -> tuple[list, int]:
    """(linhas da página, total de linhas da consulta). A consulta precisa ter ORDER BY estável (ex.: com o id no
    fim), senão uma mesma linha pode aparecer em duas páginas."""
    total = db.scalar(select(func.count()).select_from(consulta.order_by(None).subquery())) or 0
    linhas = db.execute(consulta.limit(paginacao.por_pagina)
                        .offset((paginacao.pagina - 1) * paginacao.por_pagina)).all()
    return linhas, total


def pagina(itens: list, total: int, paginacao: Paginacao) -> dict:
    """Resposta padrão das listas paginadas."""
    return {"itens": itens, "total": total, "pagina": paginacao.pagina, "por_pagina": paginacao.por_pagina}
