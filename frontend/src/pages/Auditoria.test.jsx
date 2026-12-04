// @vitest-environment jsdom
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { pagina, renderizar } from "../testes/renderizar";
import Auditoria from "./Auditoria";

const api = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("../api", () => ({ default: api, mensagemErro: () => "erro" }));

const OPCOES = { acoes: [{ codigo: "plano.alterar", rotulo: "Alterou plano" }], usuarios: [{ id: 9, nome: "Admin Rui" }] };
const REGISTRO = { id: 1, em: "2026-12-03T15:00:00Z", usuario: "Admin Rui", acao: "plano.alterar", acao_rotulo: "Alterou plano",
  entidade: "plano", entidade_id: 4, detalhe: "Valor: 120.0 → 130.0" };

describe("tela Auditoria", () => {
  beforeEach(() => {
    api.get.mockReset();
    api.get.mockImplementation((rota) => Promise.resolve(rota === "/auditoria/opcoes" ? { data: OPCOES }
      : pagina([REGISTRO], { porPagina: 25 })));
  });

  it("lista quem fez o quê, com o detalhe da mudança", async () => {
    renderizar(<Auditoria />);
    expect(await screen.findByText("Valor: 120.0 → 130.0")).toBeTruthy();
    expect(screen.getByText("plano nº 4")).toBeTruthy();
  });

  it("os filtros vão para a API e podem ser limpos", async () => {
    renderizar(<Auditoria />);
    await screen.findByText("Valor: 120.0 → 130.0");
    fireEvent.change(screen.getByLabelText("Filtrar por usuário"), { target: { value: "9" } });
    fireEvent.change(screen.getByLabelText("Filtrar por ação"), { target: { value: "plano.alterar" } });
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith("/auditoria",
      { params: { usuario_id: "9", acao: "plano.alterar", pagina: 1, por_pagina: 25 } }));
    fireEvent.click(screen.getByRole("button", { name: "Limpar filtros" }));
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith("/auditoria", { params: { pagina: 1, por_pagina: 25 } }));
  });
});
