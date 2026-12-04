// Ajuda dos testes de tela: desenha o componente dentro de um roteador (as telas usam useNavigate/useLocation)
// e limpa a página entre um teste e outro.
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach } from "vitest";

afterEach(cleanup);

export function renderizar(tela, { rota = "/", estado = null } = {}) {
  return render(<MemoryRouter initialEntries={[{ pathname: rota, state: estado }]}>{tela}</MemoryRouter>);
}

/** Resposta paginada no formato da API ({ itens, total, pagina, por_pagina }). */
export const pagina = (itens, { total = itens.length, pagina: numero = 1, porPagina = 20, ...extra } = {}) => (
  { data: { itens, total, pagina: numero, por_pagina: porPagina, ...extra } });
