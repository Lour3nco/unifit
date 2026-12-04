// @vitest-environment jsdom
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { pagina, renderizar } from "../testes/renderizar";
import Financeiro from "./Financeiro";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
const baixarArquivo = vi.hoisted(() => vi.fn());
vi.mock("../api", () => ({ default: api, baixarArquivo, mensagemErro: () => "erro" }));

const MENSALIDADE = { id: 5, aluno_id: 1, aluno: "Ana Souza", plano: "Mensal", valor: 120, data_vencimento: "2026-12-01",
  data_pagamento: "2026-12-02", status: "pago", forma_pagamento: "Pix", informado_em: null, informado_forma: null };
const RESUMO = { recebido_mes: 120, a_receber: 0, em_atraso: 0, qtd_atraso: 0, qtd_informados: 0 };
const HISTORICO = [{ acao: "pagamento.baixa", usuario: "Rita", em: "2026-12-02T13:00:00Z", detalhe: "Forma: Pix" }];

describe("tela Financeiro", () => {
  beforeEach(() => {
    api.get.mockReset();
    api.get.mockImplementation((rota) => Promise.resolve(rota.endsWith("/historico") ? { data: HISTORICO }
      : pagina([MENSALIDADE], { total: 45, resumo: RESUMO })));
    baixarArquivo.mockReset();
  });

  it("mostra quem deu baixa no histórico da mensalidade (auditoria)", async () => {
    renderizar(<Financeiro />);
    fireEvent.click(await screen.findByRole("button", { name: "Histórico" }));
    expect(await screen.findByText("Deu baixa")).toBeTruthy();
    expect(screen.getByText(/Rita/)).toBeTruthy();
    expect(api.get).toHaveBeenCalledWith("/pagamentos/5/historico");
  });

  it("pagina no servidor e exporta o filtro inteiro", async () => {
    renderizar(<Financeiro />);
    await screen.findByText("Ana Souza");
    expect(screen.getByText("Mostrando 1–20 de 45 mensalidades")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Próxima página" }));
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith("/pagamentos",
      { params: expect.objectContaining({ pagina: 2, por_pagina: 20 }) }));
    fireEvent.change(screen.getByLabelText("Filtrar por situação"), { target: { value: "pago" } });
    fireEvent.click(screen.getByRole("button", { name: "Exportar CSV" }));
    await waitFor(() => expect(baixarArquivo).toHaveBeenCalledWith(
      "/pagamentos/exportar.csv", { situacao: "pago", mes: "", busca: "" }, "financeiro-unifit.csv"));
  });
});
