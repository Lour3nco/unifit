// @vitest-environment jsdom
import { fireEvent, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { hojeISO } from "../formato";
import { renderizar } from "../testes/renderizar";
import Aulas from "./Aulas";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn() }));
vi.mock("../api", () => ({ default: api, mensagemErro: () => "erro" }));
vi.mock("../auth.jsx", () => ({ useAuth: () => ({ usuario: { nome: "Rita", perfil: "recepcao" } }) }));

const DOMINGO = { aula_id: 7, nome: "Yoga de domingo", instrutor: "Léo", instrutor_id: 3, capacidade: 15, dia_semana: 6,
  data: hojeISO(), hora_inicio: "09:00", hora_fim: "10:00", reservados: 2, presentes: 0, lotada: false,
  minha_reserva_id: null, eu_presente: false };

describe("tela Aulas & Agenda", () => {
  beforeEach(() => {
    api.get.mockReset();
    api.get.mockImplementation((rota) => Promise.resolve({ data:
      rota === "/aulas/semana" ? { inicio: "2026-11-30", fim: "2026-12-06", aulas: [DOMINGO] } : [] }));
    api.put.mockReset();
    api.put.mockImplementation(() => Promise.resolve({ data: [] }));
  });

  it("a grade tem domingo e mostra a aula de domingo", async () => {
    renderizar(<Aulas />);
    expect(await screen.findByText("Yoga de domingo")).toBeTruthy();
    expect(screen.getByText("Dom")).toBeTruthy();
    expect(screen.getByText("Semana 30 nov – 6 dez")).toBeTruthy(); // semana que atravessa o mês
  });

  it("'Editar aula' abre o formulário da MESMA aula, preenchido, e salva com PUT", async () => {
    renderizar(<Aulas />);
    fireEvent.click(await screen.findByText("Yoga de domingo"));
    fireEvent.click(await screen.findByRole("button", { name: "Editar aula" }));
    const form = screen.getByRole("heading", { name: "Editar aula" }).closest(".modal");
    expect(within(form).getByDisplayValue("Yoga de domingo")).toBeTruthy();
    expect(within(form).getByDisplayValue("Domingo")).toBeTruthy();
    expect(within(form).getByRole("button", { name: "Arquivar" })).toBeTruthy();
    fireEvent.click(within(form).getByRole("button", { name: "Salvar" }));
    await vi.waitFor(() => expect(api.put).toHaveBeenCalledWith("/aulas/7", expect.objectContaining(
      { nome: "Yoga de domingo", dia_semana: 6, capacidade: 15 })));
    expect(api.post).not.toHaveBeenCalled(); // antes criava uma aula nova
  });
});
