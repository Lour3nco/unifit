import { beforeEach, describe, expect, it, vi } from "vitest";
import { apagarToken, guardarToken, lerToken, substituirToken } from "./sessao";

function armazenamentoFalso() {
  const dados = new Map();
  return {
    getItem: (k) => (dados.has(k) ? dados.get(k) : null),
    setItem: (k, v) => dados.set(k, String(v)),
    removeItem: (k) => dados.delete(k),
  };
}

beforeEach(() => {
  vi.stubGlobal("localStorage", armazenamentoFalso());
  vi.stubGlobal("sessionStorage", armazenamentoFalso());
});

describe("Manter conectado", () => {
  it("marcado: o token vai para o localStorage (sobrevive a fechar o navegador)", () => {
    guardarToken("abc", true);
    expect(localStorage.getItem("gymai_token")).toBe("abc");
    expect(sessionStorage.getItem("gymai_token")).toBeNull();
  });

  it("desmarcado: o token vai para o sessionStorage (some ao fechar o navegador)", () => {
    guardarToken("abc", false);
    expect(sessionStorage.getItem("gymai_token")).toBe("abc");
    expect(localStorage.getItem("gymai_token")).toBeNull();
  });

  it("um login novo apaga o token do outro armazenamento", () => {
    guardarToken("antigo", true);
    guardarToken("novo", false);
    expect(localStorage.getItem("gymai_token")).toBeNull();
    expect(lerToken()).toBe("novo");
  });

  it("o token trocado (após mudar a senha) continua no mesmo armazenamento", () => {
    guardarToken("antigo", false);
    substituirToken("novo");
    expect(sessionStorage.getItem("gymai_token")).toBe("novo");
    expect(localStorage.getItem("gymai_token")).toBeNull();
  });

  it("sair apaga dos dois", () => {
    guardarToken("abc", true);
    apagarToken();
    expect(lerToken()).toBeNull();
  });

  it("navegador sem armazenamento (janela anônima bloqueada) não quebra", () => {
    const bloqueado = { getItem() { throw new Error("bloqueado"); }, setItem() { throw new Error("bloqueado"); },
      removeItem() { throw new Error("bloqueado"); } };
    vi.stubGlobal("localStorage", bloqueado);
    vi.stubGlobal("sessionStorage", bloqueado);
    expect(() => guardarToken("abc", true)).not.toThrow();
    expect(lerToken()).toBeNull();
  });
});
