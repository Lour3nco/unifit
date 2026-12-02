// Onde o token de login fica guardado no navegador.
// "Manter conectado" marcado: localStorage, que sobrevive a fechar o navegador (o backend emite um token de 7 dias).
// Desmarcado: sessionStorage, que some ao fechar o navegador (token de 60 minutos).
// Os acessos ficam em try/catch: em janela anônima ou com o armazenamento bloqueado, o navegador lança exceção.

const CHAVE = "gymai_token";

function ler(armazenamento) {
  try { return armazenamento.getItem(CHAVE); } catch { return null; }
}

export const lerToken = () => ler(sessionStorage) || ler(localStorage);

export function apagarToken() {
  for (const armazenamento of [localStorage, sessionStorage]) {
    try { armazenamento.removeItem(CHAVE); } catch { /* sem armazenamento: nada guardado */ }
  }
}

export function guardarToken(token, manterConectado) {
  apagarToken();
  try { (manterConectado ? localStorage : sessionStorage).setItem(CHAVE, token); } catch { /* sem armazenamento */ }
}

/** Token novo para a mesma sessão (ex.: após trocar a senha): fica onde o anterior estava. */
export const substituirToken = (token) => guardarToken(token, ler(sessionStorage) === null);
