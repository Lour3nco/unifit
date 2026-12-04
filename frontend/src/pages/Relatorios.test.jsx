// @vitest-environment jsdom
import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { renderizar } from "../testes/renderizar";
import Relatorios from "./Relatorios";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("../api", () => ({ default: api, mensagemErro: () => "erro" }));
// o recharts mede o tamanho do contêiner, que não existe no jsdom: os gráficos não importam neste teste
vi.mock("recharts", async (original) => ({ ...(await original()), ResponsiveContainer: () => null }));

const RELATORIO = {
  mensal: [{ mes: "2026-11", receita: 1200, novas_matriculas: 3, retornos: 0 },
    { mes: "2026-12", receita: 600, novas_matriculas: 1, retornos: 0 }],
  situacao_matriculas: { ativa: 4 }, por_plano: [{ plano: "Mensal", alunos: 4, receita_ciclo: 480 }],
  frequencia: { por_dia: [], por_hora: [], total: 30 }, aulas: { por_mes: [], mais_procuradas: [] },
  inadimplentes: [], sumidos: [], evasao: { data: null, alunos: [] },
};

describe("tela Relatórios", () => {
  it("'Exportar PDF' abre a impressão, com o cabeçalho próprio do PDF", async () => {
    api.get.mockImplementation(() => Promise.resolve({ data: RELATORIO }));
    window.print = vi.fn();
    renderizar(<Relatorios />);
    fireEvent.click(await screen.findByRole("button", { name: "Exportar PDF" }));
    expect(window.print).toHaveBeenCalledTimes(1);
    expect(screen.getByText("UniFit · Relatórios gerenciais")).toBeTruthy();
    expect(screen.getByText(/Últimos 6 meses \(nov\/26 a dez\/26\)/)).toBeTruthy();
  });
});
