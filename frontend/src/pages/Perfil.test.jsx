// @vitest-environment jsdom
// Meu perfil: QR code do 2FA (Sprint 09) e o cartão de chaves de API, que só a equipe vê (Sprint 10).
import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { renderizar } from "../testes/renderizar";
import Perfil from "./Perfil";

const URI = vi.hoisted(() => "otpauth://totp/UniFit:ana%40x.com?secret=JBSWY3DPEHPK3PXP&issuer=UniFit");
const PERFIL = vi.hoisted(() => (
  { id: 1, nome: "Ana", email: "ana@x.com", perfil: "administrador", dois_fatores: false }));

vi.mock("../auth.jsx", () => ({ useAuth: () => ({
  usuario: PERFIL, sair: () => {}, sairDeTodos: () => {}, fotoUrl: null, atualizarUsuario: () => {},
}) }));
vi.mock("../components/ChavesApi.jsx", () => ({ default: () => <p>cartão Chaves de API</p> }));
vi.mock("../api", () => ({
  default: {
    get: () => Promise.resolve({ data: PERFIL }),
    post: (url) => Promise.resolve({ data: url.endsWith("/iniciar") ? { segredo: "JBSWY3DPEHPK3PXP", uri: URI } : {} }),
  },
  mensagemErro: () => "erro",
}));

describe("configurar a verificação em duas etapas", () => {
  it("mostra o QR code e a chave escrita", async () => {
    renderizar(<Perfil />);
    fireEvent.click(await screen.findByRole("button", { name: "Configurar" }));
    const qr = await screen.findByAltText("QR code para o aplicativo autenticador");
    expect(qr.getAttribute("src")).toMatch(/^data:image\/png;base64,/);
    expect(screen.getByText("JBSW Y3DP EHPK 3PXP")).toBeTruthy();
  });
});

describe("chaves de API", () => {
  afterEach(() => { cleanup(); PERFIL.perfil = "administrador"; });

  it("aparecem para a equipe", async () => {
    renderizar(<Perfil />);
    expect(await screen.findByText("cartão Chaves de API")).toBeTruthy();
  });

  it("não aparecem para o aluno", async () => {
    PERFIL.perfil = "aluno";
    renderizar(<Perfil />);
    await screen.findByText("Dados pessoais");
    expect(screen.queryByText("cartão Chaves de API")).toBeNull();
  });
});
