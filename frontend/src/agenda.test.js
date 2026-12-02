import { describe, expect, it } from "vitest";
import { DIAS_DA_SEMANA, formularioDaAula, posicaoNaGrade, rotuloSemana, somarDias } from "./agenda";

describe("rotuloSemana", () => {
  it("semana dentro do mesmo mês", () => {
    expect(rotuloSemana("2026-12-07")).toBe("Semana 7–13 dez");
  });

  it("semana que atravessa o mês mostra os dois meses (antes: '30–5 nov')", () => {
    expect(rotuloSemana("2026-11-30")).toBe("Semana 30 nov – 6 dez");
  });

  it("semana que atravessa o ano", () => {
    expect(rotuloSemana("2026-12-28")).toBe("Semana 28 dez – 3 jan");
  });
});

describe("grade de segunda a domingo", () => {
  it("tem 7 dias, com domingo no índice 6 como no backend", () => {
    expect(DIAS_DA_SEMANA).toHaveLength(7);
    expect(DIAS_DA_SEMANA[6]).toBe("Dom");
  });

  it("o domingo da semana é a segunda + 6 dias", () => {
    expect(somarDias("2026-11-30", 6)).toBe("2026-12-06");
  });
});

describe("posicaoNaGrade", () => {
  it("aula de 1 hora tem altura para o cartão completo (antes cortava instrutor e lotação)", () => {
    const p = posicaoNaGrade({ hora_inicio: "07:00", hora_fim: "08:00" });
    expect(p.height).toBeGreaterThanOrEqual(80);
    expect(p.compacto).toBe(false);
  });

  it("aula curta usa o cartão compacto e respeita a altura mínima", () => {
    const p = posicaoNaGrade({ hora_inicio: "07:00", hora_fim: "07:15" });
    expect(p.compacto).toBe(true);
    expect(p.height).toBe(42);
  });

  it("a primeira hora da grade (06:00) fica no topo", () => {
    expect(posicaoNaGrade({ hora_inicio: "06:00", hora_fim: "07:00" }).top).toBe(0);
  });
});

describe("formularioDaAula", () => {
  const daGrade = {
    aula_id: 42, nome: "Zumba", instrutor_id: 7, dia_semana: 6, hora_inicio: "09:00", hora_fim: "10:00",
    capacidade: 15, reservados: 3, data: "2026-12-06",
  };

  it("aula aberta pela grade vira edição da MESMA aula, com os campos preenchidos (antes abria 'Nova aula')", () => {
    expect(formularioDaAula(daGrade)).toEqual({
      id: 42,
      valores: { nome: "Zumba", instrutor_id: "7", dia_semana: 6, hora_inicio: "09:00", hora_fim: "10:00", capacidade: 15 },
    });
  });

  it("aceita a aula vinda da lista, que usa 'id'", () => {
    expect(formularioDaAula({ ...daGrade, aula_id: undefined, id: 9 }).id).toBe(9);
  });

  it("sem aula é o formulário de nova aula", () => {
    const f = formularioDaAula(null);
    expect(f.id).toBeNull();
    expect(f.valores).toMatchObject({ nome: "", instrutor_id: "", dia_semana: 0 });
  });
});
