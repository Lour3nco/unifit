import axios from "axios";
import { lerToken } from "./sessao";

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || "http://localhost:8000" });

api.interceptors.request.use((config) => {
  const token = lerToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export function mensagemErro(err, padrao = "Algo deu errado. Tente novamente.") {
  if (!err.response) return "Erro 503: serviço indisponível no momento. Tente novamente em alguns instantes.";
  const detalhe = err.response.data?.detail;
  if (typeof detalhe === "string") return detalhe;
  // 422: o backend já manda a frase pronta, com o campo ("Senha: precisa ter pelo menos 8 caractere(s).")
  if (err.response.data?.mensagem) return err.response.data.mensagem;
  if (Array.isArray(detalhe)) {
    // mensagens dos nossos validadores vêm como "Value error, CPF inválido."; as padrão (em inglês) não são mostradas
    const msg = String(detalhe[0]?.msg || "");
    return msg.startsWith("Value error, ") ? msg.slice(13) : "Dados inválidos. Confira os campos e tente de novo.";
  }
  return padrao;
}

/** Baixa um arquivo gerado pela API (ex.: CSV) com o token de login, salvando com o nome sugerido pelo servidor. */
export async function baixarArquivo(rota, params, nomePadrao) {
  const resposta = await api.get(rota, { params, responseType: "blob" });
  const nome = /filename="([^"]+)"/.exec(resposta.headers["content-disposition"] || "")?.[1] || nomePadrao;
  const url = URL.createObjectURL(resposta.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = nome;
  link.click();
  URL.revokeObjectURL(url);
}

export default api;
