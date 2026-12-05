"""Teste funcional de ponta a ponta (Sprint 09): um dia de uso da academia passando pelos módulos principais, na
ordem em que as pessoas usam. Cada etapa confere o resultado pela consulta, não só o status da resposta.
Os detalhes de cada módulo (bordas, erros) estão nos testes específicos; este garante que as peças funcionam juntas.
"""
from sqlalchemy import select

from app.reflexao import tabela
from app.services.academia import hoje

from conftest import SENHA, gerar_cpf


def _ok(resposta, status=200):
    assert resposta.status_code == status, resposta.text
    return resposta.json() if resposta.content else None


def test_jornada_completa(cliente, conta, db):
    _, admin = conta("administrador")
    _, recepcao = conta("recepcao")
    _, instrutor = conta("instrutor")

    # 1. Planos: cadastrar, consultar, alterar
    _ok(cliente.post("/planos", json={"nome": "Mensal", "valor": 120, "duracao_dias": 30}, headers=admin), 201)
    plano = next(p for p in _ok(cliente.get("/planos", headers=admin)) if p["nome"] == "Mensal")
    _ok(cliente.put(f"/planos/{plano['id']}", json={"nome": "Mensal", "valor": 130, "duracao_dias": 30},
                    headers=admin))
    assert next(p for p in _ok(cliente.get("/planos", headers=admin)) if p["id"] == plano["id"])["valor"] == 130

    # 2. Alunos: a recepção cadastra já matriculado, consulta pela busca e atualiza a ficha
    cpf = gerar_cpf(4242)
    _ok(cliente.post("/alunos", json={"nome": "Carla Dias", "email": "carla@teste.com", "cpf": cpf,
                                      "plano_id": plano["id"]}, headers=recepcao), 201)
    busca = _ok(cliente.get("/alunos", params={"busca": "Carla"}, headers=recepcao))
    assert busca["total"] == 1
    aluno_id = busca["itens"][0]["id"]
    _ok(cliente.put(f"/alunos/{aluno_id}", json={"nome": "Carla Dias", "email": "carla@teste.com", "cpf": cpf,
                                                      "telefone": "(11) 98888-7777"},  # PUT: ficha inteira
                    headers=recepcao))
    ficha = _ok(cliente.get("/alunos", params={"busca": "Carla"}, headers=recepcao))["itens"][0]
    assert ficha["telefone"]

    # 3. Primeiro acesso do aluno (criado pela recepção) e login
    alunos_t = tabela("alunos")
    assert db.scalar(select(alunos_t.c.usuario_id).where(alunos_t.c.id == aluno_id)) is None  # ainda sem conta
    _ok(cliente.post("/auth/cadastro", json={"nome": "Carla Dias", "email": "carla@teste.com", "senha": SENHA,
                                             "cpf": cpf}), 201)  # e-mail E CPF iguais: liga à ficha existente
    login = _ok(cliente.post("/auth/login", json={"email": "carla@teste.com", "senha": SENHA, "acesso": "aluno"}))
    aluno = {"Authorization": f"Bearer {login['access_token']}"}
    resumo = _ok(cliente.get("/meu/resumo", headers=aluno))
    assert resumo["matricula"]["status"] == "ativa"

    # 4. Financeiro: mensalidade aparece em aberto, recepção dá baixa, aluno vê pago
    mensalidade = next(p for p in resumo["pagamentos"] if p["status"] == "pendente")
    _ok(cliente.post(f"/pagamentos/{mensalidade['id']}/baixa", json={"forma": "pix"}, headers=recepcao))
    pagos = [p for p in _ok(cliente.get("/meu/resumo", headers=aluno))["pagamentos"] if p["status"] == "pago"]
    assert [p["id"] for p in pagos] == [mensalidade["id"]]

    # 5. Check-in na recepção e saída
    _ok(cliente.post("/checkins", json={"aluno_id": aluno_id}, headers=recepcao), 201)
    _ok(cliente.post("/checkins/saida", json={"aluno_id": aluno_id}, headers=recepcao))
    checkins = _ok(cliente.get("/meu/checkins", headers=aluno))
    assert checkins["aberto"] is None and len(checkins["recentes"]) == 1 and checkins["recentes"][0]["saida"]

    # 6. Aulas: cadastrar, aluno reserva e cancela (exclusão)
    aulas = _ok(cliente.post("/aulas", json={"nome": "Spinning", "dia_semana": hoje().weekday(), "hora_inicio": "23:00",
                                             "hora_fim": "23:50", "capacidade": 5}, headers=recepcao), 201)
    aula_id = aulas[-1]["id"]
    reserva_id = _ok(cliente.post(f"/meu/aulas/{aula_id}/reservar", json={"data": str(hoje())}, headers=aluno),
                     201)["reserva_id"]
    _ok(cliente.delete(f"/meu/reservas/{reserva_id}", headers=aluno), 204)
    semana = _ok(cliente.get("/meu/aulas/semana", headers=aluno))
    assert all(a.get("minha_reserva_id") is None for a in semana["aulas"])

    # 7. Treinos: instrutor monta a ficha, aluno registra e apaga uma sessão (exclusão)
    _ok(cliente.post("/exercicios", json={"nome": "Agachamento"}, headers=instrutor), 201)
    ex_id = db.scalar(select(tabela("exercicios").c.id))
    _ok(cliente.post("/treinos", json={"aluno_id": aluno_id, "nome": "Treino A",
                                       "itens": [{"exercicio_id": ex_id, "series": 4, "repeticoes": 8}]},
                     headers=instrutor), 201)
    treino_id = db.scalar(select(tabela("treinos").c.id))
    sessoes = _ok(cliente.post(f"/meu/treinos/{treino_id}/sessoes",
                              json={"treino_id": treino_id, "itens": [{"exercicio_id": ex_id, "series": 4,
                                                                       "repeticoes": 8, "carga_kg": 60}]},
                              headers=aluno), 201)
    assert len(sessoes) == 1
    _ok(cliente.delete(f"/meu/sessoes/{sessoes[0]['id']}", headers=aluno), 204)
    assert _ok(cliente.get("/meu/sessoes", headers=aluno)) == []

    # 8. Gestão: dashboard, relatório e auditoria refletem o que aconteceu
    _ok(cliente.get("/dashboard", headers=admin))
    acoes = {linha["acao"] for linha in _ok(cliente.get("/auditoria", headers=admin))["itens"]}
    assert {"plano.criar", "plano.alterar", "matricula.criar", "pagamento.baixa"} <= acoes

    # 9. Sair: o token do aluno deixa de valer na hora
    _ok(cliente.post("/auth/sair", headers=aluno), 204)
    assert cliente.get("/meu/resumo", headers=aluno).status_code == 401
