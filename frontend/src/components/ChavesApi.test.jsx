// @vitest-environment jsdom
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderizar } from "../testes/renderizar";
import ChavesApi from "./ChavesApi";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), delete: vi.fn() }));
vi.mock("../api", () => ({ default: api, mensagemErro: (e) => e?.response?.data?.detail || "erro" }));

const ATIVA = { id: 1, nome: "SoapUI", prefixo: "unifit_AbCd", ativo: true, criado_em: "2026-12-01T12:00:00Z",
  ultimo_uso_em: null, expira_em: null };
const EXPIRADA = { ...ATIVA, id: 2, nome: "Antiga", expira_em: "2025-01-01T23:59:59Z" };
const REVOGADA = { ...ATIVA, id: 3, nome: "Após troca de senha", ativo: false };

describe("Chaves de API (Meu perfil)", () => {
  beforeEach(() => {
    for (const f of Object.values(api)) f.mockReset();
    api.get.mockImplementation(() => Promise.resolve({ data: [ATIVA, EXPIRADA, REVOGADA] }));
    api.delete.mockImplementation(() => Promise.resolve({}));
    window.confirm = vi.fn(() => true);
  });

  it("lista as chaves com o começo, o último uso e a situação de cada uma", async () => {
    renderizar(<ChavesApi />);
    expect(await screen.findByText("SoapUI")).toBeTruthy();
    expect(screen.getAllByText("unifit_AbCd…")).toHaveLength(3);
    expect(screen.getAllByText("Nunca")).toHaveLength(3);
    expect(screen.getByText("Ativa")).toBeTruthy();
    expect(screen.getByText("Expirada")).toBeTruthy();
    expect(screen.getByText("Revogada")).toBeTruthy();
  });

  it("cria a chave e mostra o valor completo uma única vez", async () => {
    api.post.mockImplementation(() => Promise.resolve({ data: { ...ATIVA, id: 9, nome: "Postman", chave: "unifit_SEGREDO123" } }));
    renderizar(<ChavesApi />);
    await screen.findByText("SoapUI");
    fireEvent.change(screen.getByLabelText("Nome da chave"), { target: { value: " Postman " } });
    fireEvent.change(screen.getByLabelText("Expira em (opcional)"), { target: { value: "2027-06-30" } });
    fireEvent.click(screen.getByRole("button", { name: "Criar chave" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/minhas-chaves", { nome: "Postman", expira_em: "2027-06-30" }));
    expect(screen.getByLabelText("Chave de API criada").value).toBe("unifit_SEGREDO123");
    expect(screen.getByText(/não será mostrada de novo/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Já copiei" }));
    expect(screen.queryByLabelText("Chave de API criada")).toBeNull(); // some e não volta
  });

  it("sem expiração, envia expira_em vazio", async () => {
    api.post.mockImplementation(() => Promise.resolve({ data: { ...ATIVA, chave: "unifit_X" } }));
    renderizar(<ChavesApi />);
    await screen.findByText("SoapUI");
    fireEvent.change(screen.getByLabelText("Nome da chave"), { target: { value: "Script" } });
    fireEvent.click(screen.getByRole("button", { name: "Criar chave" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/minhas-chaves", { nome: "Script", expira_em: null }));
  });

  it("copia a chave para a área de transferência", async () => {
    const writeText = vi.fn(() => Promise.resolve());
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    api.post.mockImplementation(() => Promise.resolve({ data: { ...ATIVA, chave: "unifit_COPIAR" } }));
    renderizar(<ChavesApi />);
    await screen.findByText("SoapUI");
    fireEvent.change(screen.getByLabelText("Nome da chave"), { target: { value: "Copia" } });
    fireEvent.click(screen.getByRole("button", { name: "Criar chave" }));
    fireEvent.click(await screen.findByRole("button", { name: "Copiar" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith("unifit_COPIAR"));
    expect(await screen.findByText("Copiada.")).toBeTruthy();
  });

  it("revoga depois de confirmar, e não revoga se cancelar", async () => {
    renderizar(<ChavesApi />);
    await screen.findByText("SoapUI");
    window.confirm = vi.fn(() => false);
    fireEvent.click(screen.getAllByRole("button", { name: "Revogar" })[0]);
    expect(api.delete).not.toHaveBeenCalled();
    window.confirm = vi.fn(() => true);
    fireEvent.click(screen.getAllByRole("button", { name: "Revogar" })[0]);
    await waitFor(() => expect(api.delete).toHaveBeenCalledWith("/minhas-chaves/1"));
    expect(await screen.findByText('Chave "SoapUI" revogada.')).toBeTruthy();
  });

  it("mostra o erro da API ao criar", async () => {
    api.post.mockImplementation(() => Promise.reject({ response: { data: { detail: "A data de expiração não pode ser no passado." } } }));
    renderizar(<ChavesApi />);
    await screen.findByText("SoapUI");
    fireEvent.change(screen.getByLabelText("Nome da chave"), { target: { value: "Errada" } });
    fireEvent.click(screen.getByRole("button", { name: "Criar chave" }));
    expect(await screen.findByText("A data de expiração não pode ser no passado.")).toBeTruthy();
  });
});
