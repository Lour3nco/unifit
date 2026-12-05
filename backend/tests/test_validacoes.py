"""Testes de validação (Sprint 09): dados inválidos, campos obrigatórios, formatos e regras de negócio recusados
com a mensagem que a tela mostra ao usuário (campo "mensagem" do 422, ou "detail" das regras de negócio)."""
import pytest

from app.validacao import mensagem

from conftest import SENHA, gerar_cpf

CADASTRO_OK = {"nome": "Ana Souza", "email": "ana@teste.com", "senha": "senha-segura-1", "cpf": gerar_cpf(900)}
PLANO_OK = {"nome": "Mensal", "valor": 120, "duracao_dias": 30}
AULA_OK = {"nome": "Spinning", "dia_semana": 1, "hora_inicio": "07:00", "hora_fim": "08:00", "capacidade": 20}


def _sem(dados: dict, campo: str) -> dict:
    return {k: v for k, v in dados.items() if k != campo}


# (descrição, rota, perfil que envia (None = sem login), corpo, mensagem esperada)
CASOS_422 = [
    ("cadastro sem nome", "/auth/cadastro", None, _sem(CADASTRO_OK, "nome"), "Nome: campo obrigatório."),
    ("cadastro com e-mail mal formado", "/auth/cadastro", None, {**CADASTRO_OK, "email": "ana@"},
     "Formato de e-mail inválido."),
    ("cadastro com senha curta", "/auth/cadastro", None, {**CADASTRO_OK, "senha": "1234567"},
     "Senha: precisa ter pelo menos 8 caractere(s)."),
    ("cadastro com senha acima do limite do bcrypt", "/auth/cadastro", None, {**CADASTRO_OK, "senha": "x" * 73},
     "Senha: pode ter no máximo 72 caracteres."),
    ("cadastro com senha muito comum", "/auth/cadastro", None, {**CADASTRO_OK, "senha": "12345678"},
     "Essa senha é muito comum e fácil de adivinhar. Escolha outra."),
    ("cadastro com senha comum em maiúsculas", "/auth/cadastro", None, {**CADASTRO_OK, "senha": "Senha123"},
     "Essa senha é muito comum e fácil de adivinhar. Escolha outra."),
    ("cadastro com um caractere repetido", "/auth/cadastro", None, {**CADASTRO_OK, "senha": "aaaaaaaaa"},
     "Essa senha é muito comum e fácil de adivinhar. Escolha outra."),
    ("cadastro com CPF inválido","/auth/cadastro", None, {**CADASTRO_OK, "cpf": "111.111.111-11"}, "CPF inválido."),
    ("cadastro sem CPF", "/auth/cadastro", None, {**CADASTRO_OK, "cpf": ""}, "Informe o CPF."),
    ("login sem senha", "/auth/login", None, {"email": "ana@teste.com"}, "Senha: campo obrigatório."),
    ("esqueci a senha sem e-mail nem telefone", "/auth/esqueci-senha", None, {}, "Informe o e-mail ou o telefone."),
    ("plano com valor negativo", "/planos", "administrador", {**PLANO_OK, "valor": -1},
     "Valor: precisa ser no mínimo 0."),
    ("plano com duração zero", "/planos", "administrador", {**PLANO_OK, "duracao_dias": 0},
     "Duração (dias): precisa ser maior que 0."),
    ("plano com valor em texto", "/planos", "administrador", {**PLANO_OK, "valor": "cem"},
     "Valor: precisa ser um número."),
    ("aula terminando antes de começar", "/aulas", "administrador", {**AULA_OK, "hora_fim": "06:00"},
     "A hora de término deve ser depois da hora de início."),
    ("aula com dia da semana 7", "/aulas", "administrador", {**AULA_OK, "dia_semana": 7},
     "Dia da semana: pode ser no máximo 6."),
    ("aula sem vaga", "/aulas", "administrador", {**AULA_OK, "capacidade": 0}, "Capacidade: precisa ser no mínimo 1."),
    ("aula com horário inválido", "/aulas", "administrador", {**AULA_OK, "hora_inicio": "25:00"},
     "Hora de início: horário inválido."),
    ("aluno da recepção sem plano", "/alunos", "recepcao", {"nome": "Bruno Lima"}, "Plano: campo obrigatório."),
    ("aluno com altura impossível", "/alunos", "recepcao", {"nome": "Bruno Lima", "plano_id": 1, "altura_cm": 20},
     "Altura (cm): precisa ser no mínimo 50."),
    ("aluno com CPF inválido", "/alunos", "recepcao", {"nome": "Bruno Lima", "plano_id": 1, "cpf": "123"},
     "CPF inválido."),
    ("exercício com nome de 1 letra", "/exercicios", "instrutor", {"nome": "A"},
     "Nome: precisa ter pelo menos 2 caractere(s)."),
    ("treino sem exercícios", "/treinos", "instrutor", {"aluno_id": 1, "nome": "Treino A", "itens": []},
     "Exercícios: informe pelo menos 1."),
    ("chave de API vencendo no passado", "/minhas-chaves", "administrador", {"nome": "ERP", "expira_em": "2000-01-01"},
     "A data de expiração não pode ser no passado."),
    ("troca de senha com nova senha curta", "/perfil/senha", "aluno", {"senha_atual": SENHA, "nova_senha": "123"},
     "Nova senha: precisa ter pelo menos 8 caractere(s)."),
    ("troca para uma senha muito comum", "/perfil/senha", "aluno", {"senha_atual": SENHA, "nova_senha": "password"},
     "Essa senha é muito comum e fácil de adivinhar. Escolha outra."),
    ("código do 2FA com letras de menos", "/perfil/dois-fatores/ativar", "administrador", {"codigo": "12"},
     "Código: precisa ter pelo menos 6 caractere(s)."),
]


@pytest.mark.parametrize("descricao,rota,perfil,corpo,esperado", CASOS_422, ids=[c[0] for c in CASOS_422])
def test_dado_invalido_e_recusado_com_mensagem_clara(cliente, conta, descricao, rota, perfil, corpo, esperado):
    cab = conta(perfil)[1] if perfil else {}
    r = cliente.post(rota, json=corpo, headers=cab)
    assert r.status_code == 422, r.text
    assert r.json()["mensagem"] == esperado
    assert isinstance(r.json()["detail"], list)  # a lista original continua para quem integra pela API


def test_perfil_com_data_de_nascimento_no_futuro(cliente, conta):
    _, cab = conta("aluno")
    r = cliente.put("/perfil", json={"nome": "Ana", "data_nascimento": "2999-01-01"}, headers=cab)
    assert r.status_code == 422 and r.json()["mensagem"] == "Data de nascimento inválida."


def test_json_quebrado_tem_mensagem(cliente):
    r = cliente.post("/auth/login", content=b"{nao e json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and "JSON" in r.json()["mensagem"]


def test_parametro_de_consulta_invalido(cliente, conta):
    _, cab = conta("administrador")
    r = cliente.get("/pagamentos", params={"pagina": "abc"}, headers=cab)
    assert r.status_code == 422 and r.json()["mensagem"].endswith("precisa ser um número inteiro.")


def test_mensagem_sem_erros_nao_quebra():
    assert mensagem([]) == "Dados inválidos."


# ---------------------------------------------------------------- regras de negócio (409/400/404)

def test_cadastro_com_email_ja_usado(cliente):
    assert cliente.post("/auth/cadastro", json=CADASTRO_OK).status_code == 201
    r = cliente.post("/auth/cadastro", json={**CADASTRO_OK, "cpf": gerar_cpf(901)})
    assert r.status_code == 409 and "e-mail" in r.json()["detail"]


def test_cadastro_com_cpf_ja_usado(cliente):
    cliente.post("/auth/cadastro", json=CADASTRO_OK)
    r = cliente.post("/auth/cadastro", json={**CADASTRO_OK, "email": "outra@teste.com"})
    assert r.status_code == 409 and "CPF" in r.json()["detail"]


def test_matricula_em_plano_que_nao_existe(cliente, conta):
    _, cab = conta("recepcao")
    r = cliente.post("/alunos", json={"nome": "Bruno Lima", "plano_id": 999_999}, headers=cab)
    assert r.status_code in (400, 404) and r.json()["detail"]


def test_login_com_senha_errada_nao_diz_se_o_email_existe(cliente, conta):
    u, _ = conta("aluno")
    errada = cliente.post("/auth/login", json={"email": u.email, "senha": "errada-123"}).json()["detail"]
    inexistente = cliente.post("/auth/login", json={"email": "ninguem@x.com", "senha": "errada-123"}).json()["detail"]
    assert errada == inexistente == "E-mail ou senha incorretos."
