// @vitest-environment jsdom
// Testes de navegação: qual tela abre em cada endereço, para cada perfil, e para onde vai quem não pode vê-la.
// As telas são trocadas por marcadores ("tela X"): aqui só importa o roteamento, não o conteúdo de cada uma.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const sessao = vi.hoisted(() => ({ usuario: null, sair: () => {} }));
const resumo = vi.hoisted(() => ({ atual: null }));

vi.mock("./auth.jsx", () => ({
  useAuth: () => ({ usuario: sessao.usuario, carregando: false, semConexao: false, verificar: () => {},
    sair: sessao.sair, fotoUrl: null }),
}));
vi.mock("./api", () => ({ default: { get: () => (resumo.atual === "falha" ? Promise.reject(new Error("rede"))
  : Promise.resolve({ data: resumo.atual })) } }));

vi.mock("./pages/Login.jsx", () => ({ default: () => <p>tela Login</p> }));
vi.mock("./pages/Cadastro.jsx", () => ({ default: () => <p>tela Cadastro</p> }));
vi.mock("./pages/EscolherPlano.jsx", () => ({ default: () => <p>tela EscolherPlano</p> }));
vi.mock("./pages/EsqueciSenha.jsx", () => ({
  default: () => <p>tela EsqueciSenha</p>, ConfirmarEmail: () => <p>tela ConfirmarEmail</p>,
  CriarSenha: () => <p>tela CriarSenha</p>, PrimeiroAcesso: () => <p>tela PrimeiroAcesso</p>,
  RedefinirSenha: () => <p>tela RedefinirSenha</p>,
}));
vi.mock("./pages/Dashboard.jsx", () => ({ default: () => <p>tela Dashboard</p> }));
vi.mock("./pages/Inicio.jsx", () => ({ default: () => <p>tela Inicio</p> }));
vi.mock("./pages/Perfil.jsx", () => ({ default: () => <p>tela Perfil</p> }));
vi.mock("./pages/MeusTreinos.jsx", () => ({ default: () => <p>tela MeusTreinos</p> }));
vi.mock("./pages/MeuCheckin.jsx", () => ({ default: () => <p>tela MeuCheckin</p> }));
vi.mock("./pages/MeusPagamentos.jsx", () => ({ default: () => <p>tela MeusPagamentos</p> }));
vi.mock("./pages/Alunos.jsx", () => ({ default: () => <p>tela Alunos</p> }));
vi.mock("./pages/PlanosMatriculas.jsx", () => ({ default: () => <p>tela PlanosMatriculas</p> }));
vi.mock("./pages/Financeiro.jsx", () => ({ default: () => <p>tela Financeiro</p> }));
vi.mock("./pages/CheckinRecepcao.jsx", () => ({ default: () => <p>tela CheckinRecepcao</p> }));
vi.mock("./pages/Treinos.jsx", () => ({ default: () => <p>tela Treinos</p> }));
vi.mock("./pages/Postura.jsx", () => ({ default: () => <p>tela Postura</p> }));
vi.mock("./pages/Relatorios.jsx", () => ({ default: () => <p>tela Relatorios</p> }));
vi.mock("./pages/Usuarios.jsx", () => ({ default: () => <p>tela Usuarios</p> }));
vi.mock("./pages/Aulas.jsx", () => ({ default: () => <p>tela Aulas</p> }));
vi.mock("./pages/Auditoria.jsx", () => ({ default: () => <p>tela Auditoria</p> }));

import App from "./App";

afterEach(cleanup);

const PLANO_EM_DIA = { matricula: { status: "ativa", fim: "2999-12-31" }, pagamentos: [{ status: "pago" }] };
const PLANO_VENCIDO = { matricula: { status: "ativa", fim: "2000-01-01" }, pagamentos: [{ status: "pago" }] };

function Endereco() {
  return <output data-testid="endereco">{useLocation().pathname}</output>;
}

function abrir(rota, perfil = null, { estado = null } = {}) {
  sessao.usuario = perfil && { id: 1, nome: "Ana Teste", email: "ana@x.com", perfil };
  return render(
    <MemoryRouter initialEntries={[{ pathname: rota, state: estado }]}>
      <App />
      <Endereco />
    </MemoryRouter>,
  );
}

const endereco = () => screen.getByTestId("endereco").textContent;
const itensDoMenu = () => within(screen.getByRole("navigation", { name: "Principal" }))
  .getAllByRole("button").map((b) => b.textContent);

describe("sem login", () => {
  beforeEach(() => { resumo.atual = null; });

  it("tela interna volta para o login, guardando para onde ia", async () => {
    abrir("/financeiro");
    expect(await screen.findByText("tela Login")).toBeTruthy();
    expect(endereco()).toBe("/");
  });

  it.each([
    ["/cadastro", "tela Cadastro"],
    ["/esqueci-senha", "tela EsqueciSenha"],
    ["/primeiro-acesso", "tela PrimeiroAcesso"],
    ["/redefinir-senha", "tela RedefinirSenha"],
    ["/confirmar-email", "tela ConfirmarEmail"],
    ["/criar-senha", "tela CriarSenha"],
  ])("a tela pública %s abre sem login", async (rota, tela) => {
    abrir(rota);
    expect(await screen.findByText(tela)).toBeTruthy();
  });
});

describe("menu de cada perfil", () => {
  beforeEach(() => { resumo.atual = PLANO_EM_DIA; });

  it.each([
    ["administrador", ["Dashboard", "Alunos", "Planos e matrículas", "Aulas & Agenda", "Financeiro", "Check-in",
      "Treinos", "Análise de postura", "Relatórios", "Usuários", "Auditoria"]],
    ["recepcao", ["Dashboard", "Alunos", "Planos e matrículas", "Aulas & Agenda", "Financeiro", "Check-in"]],
    ["instrutor", ["Dashboard", "Alunos", "Aulas & Agenda", "Treinos", "Análise de postura"]],
    ["aluno", ["Início", "Pagamentos", "Aulas & Agenda", "Check-in", "Treinos"]],
  ])("%s vê só os itens do seu perfil", async (perfil, esperado) => {
    abrir("/", perfil);
    await waitFor(() => expect(itensDoMenu()).toEqual(esperado));
  });

  it.each([
    ["administrador", "/dashboard"],
    ["recepcao", "/dashboard"],
    ["instrutor", "/dashboard"],
    ["aluno", "/inicio"],
  ])("%s entra pela primeira tela do menu", async (perfil, rota) => {
    abrir("/", perfil);
    await waitFor(() => expect(endereco()).toBe(rota));
  });

  it("clicar num item do menu abre a tela e marca o item como atual", async () => {
    abrir("/dashboard", "administrador");
    fireEvent.click(await screen.findByRole("button", { name: "Financeiro" }));
    expect(await screen.findByText("tela Financeiro")).toBeTruthy();
    expect(endereco()).toBe("/financeiro");
    expect(screen.getByRole("button", { name: "Financeiro" }).getAttribute("aria-current")).toBe("page");
  });

  it("o card do usuário abre Meu perfil, para qualquer perfil", async () => {
    abrir("/dashboard", "instrutor");
    fireEvent.click(await screen.findByTitle("Meu perfil"));
    expect(await screen.findByText("tela Perfil")).toBeTruthy();
  });

  it("o botão de sair encerra a sessão e volta ao início", async () => {
    const sair = vi.fn(() => { sessao.usuario = null; });
    sessao.sair = sair;
    abrir("/financeiro", "recepcao");
    fireEvent.click(await screen.findByRole("button", { name: "Sair" }));
    expect(sair).toHaveBeenCalled();
    expect(await screen.findByText("tela Login")).toBeTruthy();
    expect(endereco()).toBe("/");
  });
});

describe("permissões e redirecionamentos", () => {
  beforeEach(() => { resumo.atual = PLANO_EM_DIA; });

  it.each([
    ["recepcao", "/usuarios", "/dashboard"],
    ["recepcao", "/postura", "/dashboard"],
    ["instrutor", "/financeiro", "/dashboard"],
    ["instrutor", "/auditoria", "/dashboard"],
    ["aluno", "/alunos", "/inicio"],
    ["aluno", "/relatorios", "/inicio"],
  ])("%s abrindo %s (sem permissão) vai para %s", async (perfil, rota, destino) => {
    abrir(rota, perfil);
    await waitFor(() => expect(endereco()).toBe(destino));
  });

  it("endereço que não existe vai para a tela de entrada", async () => {
    abrir("/nao-existe", "administrador");
    await waitFor(() => expect(endereco()).toBe("/dashboard"));
  });

  it("depois do login volta para a tela que estava aberta, se o perfil puder vê-la", async () => {
    abrir("/nao-existe", "administrador", { estado: { voltar: "/relatorios" } });
    await waitFor(() => expect(endereco()).toBe("/relatorios"));
  });

  it("mas não para uma tela que o perfil não acessa", async () => {
    abrir("/nao-existe", "recepcao", { estado: { voltar: "/relatorios" } });
    await waitFor(() => expect(endereco()).toBe("/dashboard"));
  });

  it("o endereço antigo /meus-dados leva ao Início", async () => {
    abrir("/meus-dados", "aluno");
    await waitFor(() => expect(endereco()).toBe("/inicio"));
  });

  it("a mesma rota abre a tela certa para cada perfil (Check-in)", async () => {
    abrir("/check-in", "aluno");
    expect(await screen.findByText("tela MeuCheckin")).toBeTruthy();
    cleanup();
    abrir("/check-in", "recepcao");
    expect(await screen.findByText("tela CheckinRecepcao")).toBeTruthy();
  });
});

describe("aluno conforme a situação do plano", () => {
  it("com plano vencido só alcança Pagamentos", async () => {
    resumo.atual = PLANO_VENCIDO;
    abrir("/treinos", "aluno");
    await waitFor(() => expect(endereco()).toBe("/pagamentos"));
    expect(itensDoMenu()).toEqual(["Pagamentos"]);
  });

  it("com plano vencido ainda abre Meu perfil", async () => {
    resumo.atual = PLANO_VENCIDO;
    abrir("/perfil", "aluno");
    expect(await screen.findByText("tela Perfil")).toBeTruthy();
  });

  it("sem nenhum plano escolhe o plano antes de entrar", async () => {
    resumo.atual = { matricula: null, pagamentos: [] };
    abrir("/inicio", "aluno");
    expect(await screen.findByText("tela EscolherPlano")).toBeTruthy();
  });

  it("quem deve a primeira mensalidade entra direto em Pagamentos", async () => {
    resumo.atual = { matricula: { status: "ativa", fim: "2999-12-31" }, pagamentos: [{ status: "pendente" }] };
    abrir("/", "aluno");
    await waitFor(() => expect(endereco()).toBe("/pagamentos"));
  });

  it("o resumo do plano que não carrega não tranca o aluno fora (a API continua barrando)", async () => {
    resumo.atual = "falha";
    abrir("/treinos", "aluno");
    expect(await screen.findByText("tela MeusTreinos")).toBeTruthy();
  });
});
