// @vitest-environment jsdom
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { pagina, renderizar } from "../testes/renderizar";
import Alunos from "./Alunos";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn() }));
const baixarArquivo = vi.hoisted(() => vi.fn());
vi.mock("../api", () => ({ default: api, baixarArquivo, mensagemErro: () => "erro" }));
vi.mock("../auth.jsx", () => ({ useAuth: () => ({ usuario: { nome: "Rita", perfil: "recepcao" } }) }));

const ANA = { id: 1, nome: "Ana Souza", email: "ana@teste.com", numero_matricula: "2026000001", plano: "Mensal",
  categoria: "ativo", matricula_fim: "2026-12-31", ultimo_checkin: null, na_academia: false };
const CONTAGEM = { todos: 25, ativo: 10, pendente: 9, inativo: 6 };
const parametros = () => api.get.mock.calls.filter(([rota]) => rota === "/alunos").map(([, c]) => c.params);

describe("tela Alunos (paginação no servidor)", () => {
  beforeEach(() => {
    api.get.mockReset();
    api.get.mockImplementation((rota) => Promise.resolve(rota === "/planos" ? { data: [] }
      : pagina([ANA], { total: 25, porPagina: 10, contagem: CONTAGEM })));
    baixarArquivo.mockReset();
  });

  it("mostra a situação calculada pelo servidor e a contagem de cada filtro", async () => {
    renderizar(<Alunos />);
    expect(await screen.findByText("Ana Souza")).toBeTruthy();
    expect(screen.getByText("Ativo")).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Pendentes (9)" })).toBeTruthy();
    expect(screen.getByText("Mostrando 1–10 de 25 alunos")).toBeTruthy();
  });

  it("o filtro de situação e a página vão para a API", async () => {
    renderizar(<Alunos />);
    await screen.findByText("Ana Souza");
    fireEvent.click(screen.getByRole("tab", { name: /Inativos/ }));
    await waitFor(() => expect(parametros().at(-1)).toMatchObject({ situacao: "inativo", pagina: 1, por_pagina: 10 }));
    fireEvent.click(screen.getByRole("button", { name: "3" }));
    await waitFor(() => expect(parametros().at(-1)).toMatchObject({ situacao: "inativo", pagina: 3 }));
  });

  it("chega do Dashboard com a busca preenchida", async () => {
    renderizar(<Alunos />, { rota: "/alunos", estado: { busca: "ana" } });
    expect(screen.getByLabelText("Buscar aluno").value).toBe("ana");
    await waitFor(() => expect(parametros().at(-1)).toMatchObject({ busca: "ana" }));
  });

  it("chega do Dashboard com o formulário de novo aluno aberto", async () => {
    renderizar(<Alunos />, { rota: "/alunos", estado: { novoAluno: true } });
    expect(await screen.findByRole("heading", { name: "Novo aluno" })).toBeTruthy();
  });

  it("exporta pelo servidor com a busca e o filtro atuais", async () => {
    renderizar(<Alunos />);
    await screen.findByText("Ana Souza");
    fireEvent.click(screen.getByRole("tab", { name: /Ativos/ }));
    fireEvent.click(screen.getByRole("button", { name: "Exportar CSV" }));
    await waitFor(() => expect(baixarArquivo).toHaveBeenCalledWith(
      "/alunos/exportar.csv", { busca: "", situacao: "ativo" }, "alunos-unifit.csv"));
  });
});
