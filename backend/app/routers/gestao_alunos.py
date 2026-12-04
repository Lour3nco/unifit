"""Tela "Alunos" da equipe: busca, cadastro e edição, com a situação de cada aluno."""
import re
from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import exige_perfis
from ..perfis import normalizar_perfil
from ..reflexao import tabela
from ..schemas import AlunoIn, AlunoNovoIn
from ..services import auditoria
from ..services.exportacao import data_br, resposta_csv
from ..services.paginacao import Paginacao, pagina, paginar
from ..services.academia import (EM_ABERTO, JANELA_CHECKIN, criar_matricula, exige_aluno, exige_plano_ativo, hoje,
                                 no_fuso_da_academia, salvar_aluno, ultima_matricula_id, utc)

router = APIRouter(prefix="/alunos", tags=["alunos"])
ver = exige_perfis("administrador", "recepcao", "instrutor")
editar = exige_perfis("administrador", "recepcao")

CAMPOS = ("id", "numero_matricula", "nome", "cpf", "email", "telefone", "data_nascimento", "sexo", "altura_cm", "peso_kg")


def _situacoes(db: Session, ids: list) -> dict:
    """Plano atual, último check-in, mensalidades em atraso e presença agora, por aluno."""
    if not ids:
        return {}
    mat, pag, planos, chk = tabela("matriculas"), tabela("pagamentos"), tabela("planos"), tabela("checkins")
    dia = hoje()
    saida = {i: {"plano": None, "matricula_status": None, "matricula_fim": None, "vigente": False,
                 "ultimo_checkin": None, "atrasados": 0, "na_academia": False} for i in ids}

    ultimas = db.execute(
        select(mat.c.aluno_id, mat.c.status, mat.c.data_fim, planos.c.nome)
        .select_from(mat.join(planos, planos.c.id == mat.c.plano_id))
        .where(mat.c.aluno_id.in_(ids))
        .distinct(mat.c.aluno_id).order_by(mat.c.aluno_id, mat.c.data_inicio.desc(), mat.c.id.desc())
    ).all()
    for aluno_id, st, fim, plano in ultimas:
        saida[aluno_id].update(plano=plano, matricula_status=str(st), matricula_fim=fim,
                               vigente=str(st) == "ativa" and (fim is None or fim >= dia))

    for aluno_id, ultimo in db.execute(select(chk.c.aluno_id, func.max(chk.c.data_hora))
                                       .where(chk.c.aluno_id.in_(ids)).group_by(chk.c.aluno_id)).all():
        saida[aluno_id]["ultimo_checkin"] = utc(ultimo)

    for (aluno_id,) in db.execute(select(chk.c.aluno_id).distinct().where(
            chk.c.aluno_id.in_(ids), chk.c.data_saida.is_(None),
            chk.c.data_hora >= func.now() - JANELA_CHECKIN)).all():
        saida[aluno_id]["na_academia"] = True

    for aluno_id, n in db.execute(
            select(mat.c.aluno_id, func.count()).select_from(pag.join(mat, mat.c.id == pag.c.matricula_id))
            .where(mat.c.aluno_id.in_(ids), pag.c.status.in_(EM_ABERTO), pag.c.data_vencimento < dia)
            .group_by(mat.c.aluno_id)).all():
        saida[aluno_id]["atrasados"] = n
    return saida


def _com_situacao(db: Session, linhas: list) -> list:
    extra = _situacoes(db, [l["id"] for l in linhas])
    return [{**{k: l.get(k) for k in CAMPOS}, "tem_conta": l.get("usuario_id") is not None, **extra[l["id"]]}
            for l in linhas]


SituacaoAluno = Literal["", "ativo", "pendente", "inativo"]
ROTULO_SITUACAO = {"ativo": "Ativo", "pendente": "Pendente", "inativo": "Inativo"}


def _situacao_sql(alu):
    """(junção com a última matrícula, expressão da situação do aluno), calculada no banco para poder filtrar e
    paginar: em atraso, ou com matrícula que não está valendo (vencida, trancada, cancelada) = "pendente"; plano
    valendo e em dia = "ativo"; nunca matriculado = "inativo"."""
    mat, pag = tabela("matriculas"), tabela("pagamentos")
    dia = hoje()
    ultima = (select(mat.c.aluno_id, mat.c.status, mat.c.data_fim).distinct(mat.c.aluno_id)
              .order_by(mat.c.aluno_id, mat.c.data_inicio.desc(), mat.c.id.desc())).subquery()
    em_atraso = (select(pag.c.id).select_from(pag.join(mat, mat.c.id == pag.c.matricula_id))
                 .where(mat.c.aluno_id == alu.c.id, pag.c.status.in_(EM_ABERTO), pag.c.data_vencimento < dia)).exists()
    vigente = (ultima.c.status == "ativa") & or_(ultima.c.data_fim.is_(None), ultima.c.data_fim >= dia)
    situacao = case((em_atraso, "pendente"), (vigente, "ativo"), (ultima.c.status.is_not(None), "pendente"),
                    else_="inativo")
    return alu.outerjoin(ultima, ultima.c.aluno_id == alu.c.id), situacao


def _consulta(busca: str, ve_cpf: bool):
    """(consulta dos alunos que batem com a busca, já com a coluna "categoria", expressão da situação)."""
    alu = tabela("alunos")
    juncao, situacao = _situacao_sql(alu)
    q = select(alu, situacao.label("categoria")).select_from(juncao).order_by(alu.c.nome, alu.c.id)
    termo = busca.strip()
    if termo:
        conds = [alu.c.nome.ilike(f"%{termo}%"), alu.c.email.ilike(f"%{termo}%")]
        digitos = re.sub(r"\D", "", termo)
        if digitos:
            conds.append(alu.c.numero_matricula.like(f"%{digitos}%"))
            if ve_cpf:  # S10 (LGPD, minimização): o instrutor monta treinos e não busca por CPF
                conds.append(alu.c.cpf.like(f"%{digitos}%"))
        q = q.where(or_(*conds))
    return q, situacao


def _ve_cpf(usuario) -> bool:
    return normalizar_perfil(usuario.perfil) != "instrutor"


def _para_tela(db: Session, linhas, ve_cpf: bool) -> list:
    alunos = [dict(l._mapping) for l in linhas]
    if not ve_cpf:
        for a in alunos:
            a["cpf"] = None
    return [{**a, "categoria": l["categoria"]} for a, l in zip(_com_situacao(db, alunos), alunos)]


@router.get("")
def listar(busca: str = "", situacao: SituacaoAluno = "", paginacao: Paginacao = Depends(),
           db: Session = Depends(get_db), usuario=Depends(ver)):
    """Página de alunos (busca por nome, e-mail, matrícula ou CPF), com a contagem por situação da busca inteira."""
    ve_cpf = _ve_cpf(usuario)
    q, expr_situacao = _consulta(busca, ve_cpf)
    busca_inteira = q.subquery()
    por_situacao = dict(db.execute(select(busca_inteira.c.categoria, func.count())
                                   .group_by(busca_inteira.c.categoria)).all())
    if situacao:
        q = q.where(expr_situacao == situacao)
    linhas, total = paginar(db, q, paginacao)
    contagem = {"todos": sum(por_situacao.values()), **{k: por_situacao.get(k, 0) for k in ROTULO_SITUACAO}}
    return jsonable_encoder({**pagina(_para_tela(db, linhas, ve_cpf), total, paginacao), "contagem": contagem})


@router.get("/exportar.csv")
def exportar(busca: str = "", situacao: SituacaoAluno = "", db: Session = Depends(get_db), usuario=Depends(ver)):
    """Todos os alunos da busca e do filtro (não só a página aberta), em CSV para o Excel."""
    ve_cpf = _ve_cpf(usuario)
    q, expr_situacao = _consulta(busca, ve_cpf)
    if situacao:
        q = q.where(expr_situacao == situacao)
    alunos = _para_tela(db, db.execute(q).all(), ve_cpf)
    cabecalho = ["Matrícula", "Nome", "E-mail", "CPF", "Telefone", "Plano", "Situação", "Vencimento", "Último check-in"]
    linhas = [[a["numero_matricula"], a["nome"], a["email"], a["cpf"], a["telefone"], a["plano"],
               ROTULO_SITUACAO[a["categoria"]], data_br(a["matricula_fim"]),
               data_br(no_fuso_da_academia(a["ultimo_checkin"]))]
              for a in alunos]
    return resposta_csv("alunos-unifit.csv", cabecalho, linhas)


@router.post("", status_code=201)
def criar(dados: AlunoNovoIn, db: Session = Depends(get_db), autor=Depends(editar)):
    """Novo aluno já matriculado: o número de matrícula é gerado pelo banco."""
    exige_plano_ativo(db, dados.plano_id)  # valida antes de gravar o aluno
    valores = dados.model_dump(exclude={"plano_id", "data_inicio"})
    # aluno e matrícula na mesma transação: se a matrícula falhar, o aluno também não fica gravado
    aluno_id = salvar_aluno(db, {**valores, "nome": dados.nome.strip()}, commit=False)
    plano = criar_matricula(db, aluno_id, dados.plano_id, dados.data_inicio, commit=False)
    auditoria.registrar(db, autor, auditoria.MATRICULA_CRIAR, ultima_matricula_id(db, aluno_id),
                        f"{dados.nome.strip()} (aluno novo) no plano {plano}")
    db.commit()
    return jsonable_encoder(_com_situacao(db, [exige_aluno(db, aluno_id)])[0])


@router.put("/{aluno_id}")
def alterar(aluno_id: int, dados: AlunoIn, db: Session = Depends(get_db), _=Depends(editar)):
    salvar_aluno(db, {**dados.model_dump(), "nome": dados.nome.strip()}, aluno_id)
    return jsonable_encoder(_com_situacao(db, [exige_aluno(db, aluno_id)])[0])
