// @vitest-environment jsdom
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderizar } from "../testes/renderizar";
import Login from "./Login";

const entrar = vi.fn();
const entrarComCodigo = vi.fn();
vi.mock("../auth.jsx", () => ({ useAuth: () => ({ entrar, entrarComCodigo, aviso: "" }) }));

function preencherEEntrar(container) {
  fireEvent.change(container.querySelector('input[type="email"]'), { target: { value: " ana@teste.com " } });
  fireEvent.change(container.querySelector('input[type="password"]'), { target: { value: "senha-123" } });
  fireEvent.click(screen.getByRole("button", { name: "Entrar no painel" }));
}

describe("tela de login", () => {
  // sempre mockImplementation: no Vitest 5, mockResolvedValue no beforeEach com outra implementação no teste fazia a
  // rejeição do teste de erro escapar como falha
  beforeEach(() => { entrar.mockReset(); entrar.mockImplementation(() => Promise.resolve()); });

  it("entra com 'Manter conectado' marcado por padrão", async () => {
    const { container } = renderizar(<Login aba="aluno" onAba={() => {}} />);
    preencherEEntrar(container);
    await waitFor(() => expect(entrar).toHaveBeenCalledWith("ana@teste.com", "senha-123", "aluno", true));
  });

  it("desmarcar 'Manter conectado' pede a sessão curta", async () => {
    const { container } = renderizar(<Login aba="equipe" onAba={() => {}} />);
    fireEvent.click(screen.getByLabelText(/Manter conectado/));
    preencherEEntrar(container);
    await waitFor(() => expect(entrar).toHaveBeenCalledWith("ana@teste.com", "senha-123", "equipe", false));
  });

  it("mostra o erro da API", async () => {
    entrar.mockImplementation(() => Promise.reject({ response: { data: { detail: "E-mail ou senha incorretos." } } }));
    const { container } = renderizar(<Login aba="aluno" onAba={() => {}} />);
    preencherEEntrar(container);
    expect(await screen.findByText("E-mail ou senha incorretos.")).toBeTruthy();
  });

  it("'Primeiro acesso' só aparece na aba do aluno", () => {
    renderizar(<Login aba="aluno" onAba={() => {}} onPrimeiroAcesso={() => {}} />);
    expect(screen.getByRole("button", { name: "Primeiro acesso" })).toBeTruthy();
    renderizar(<Login aba="equipe" onAba={() => {}} onPrimeiroAcesso={() => {}} />);
    expect(screen.getAllByRole("button", { name: "Primeiro acesso" })).toHaveLength(1);
  });

  it("com verificação em duas etapas, pede o código e entra com o desafio", async () => {
    entrar.mockImplementation(() => Promise.resolve({ desafio: "d-123" }));
    entrarComCodigo.mockImplementation(() => Promise.resolve());
    const { container } = renderizar(<Login aba="equipe" onAba={() => {}} />);
    preencherEEntrar(container);
    const campo = await screen.findByLabelText("Código");
    fireEvent.change(campo, { target: { value: "12a3 456" } });
    expect(campo.value).toBe("123456"); // só dígitos
    fireEvent.click(screen.getByRole("button", { name: "Entrar" }));
    await waitFor(() => expect(entrarComCodigo).toHaveBeenCalledWith("d-123", "123456", true));
  });

  it("'Voltar' na etapa do código retorna para a senha", async () => {
    entrar.mockImplementation(() => Promise.resolve({ desafio: "d-123" }));
    const { container } = renderizar(<Login aba="equipe" onAba={() => {}} />);
    preencherEEntrar(container);
    fireEvent.click(await screen.findByRole("button", { name: "Voltar" }));
    expect(screen.getByRole("button", { name: "Entrar no painel" })).toBeTruthy();
  });
});
