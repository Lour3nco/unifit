import { createContext, useCallback, useContext, useEffect, useState } from "react";
import api from "./api";
import { apagarToken, guardarToken, lerToken, substituirToken } from "./sessao";

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [usuario, setUsuario] = useState(null);
  const [carregando, setCarregando] = useState(true);
  const [semConexao, setSemConexao] = useState(false); // backend fora do ar ao abrir: não desloga
  const [aviso, setAviso] = useState(""); // mostrado na tela de login (ex.: sessão expirada)
  const [fotoUrl, setFotoUrl] = useState(null); // foto do perfil (blob local: a rota da foto pede o token)

  const verificar = useCallback(() => {
    if (!lerToken()) return setCarregando(false);
    setCarregando(true);
    setSemConexao(false);
    api.get("/auth/me")
      .then((r) => setUsuario(r.data))
      .catch((e) => {
        if (e.response?.status === 401) apagarToken(); // token vencido/inválido
        else setSemConexao(true); // sem resposta da API: mantém o token e oferece tentar de novo
      })
      .finally(() => setCarregando(false));
  }, []);

  useEffect(() => { verificar(); }, [verificar]);

  // busca a foto quando o usuário entra ou troca de foto (foto_versao muda a cada troca)
  useEffect(() => {
    if (!usuario?.foto_versao) { setFotoUrl(null); return undefined; }
    let url = null;
    let vivo = true;
    api.get("/perfil/foto", { responseType: "blob" })
      .then((r) => { if (vivo) { url = URL.createObjectURL(r.data); setFotoUrl(url); } })
      .catch(() => { if (vivo) setFotoUrl(null); });
    return () => { vivo = false; if (url) URL.revokeObjectURL(url); };
  }, [usuario?.id, usuario?.foto_versao]);

  // tela "Meu perfil": nome/foto mudaram (sem precisar de novo login)
  const atualizarUsuario = useCallback((parcial) => setUsuario((u) => (u ? { ...u, ...parcial } : u)), []);
  // troca de senha: o token antigo deixa de valer e o backend devolve outro para este aparelho
  const trocarToken = useCallback((token) => substituirToken(token), []);

  // qualquer 401 com sessão aberta (token expirado, conta desativada) volta para o login
  useEffect(() => {
    const id = api.interceptors.response.use(undefined, (erro) => {
      const rota = erro.config?.url || "";
      if (erro.response?.status === 401 && !rota.startsWith("/auth/") && lerToken()) {
        apagarToken();
        setUsuario(null);
        setAviso(erro.response.data?.detail || "Sua sessão expirou. Entre novamente.");
      }
      return Promise.reject(erro);
    });
    return () => api.interceptors.response.eject(id);
  }, []);

  // cadastro e criação de senha entram direto e ficam conectados, como no login com a opção marcada
  function guardar(data, manterConectado = true) {
    guardarToken(data.access_token, manterConectado);
    setAviso("");
    setUsuario(data.usuario);
  }

  async function entrar(email, senha, acesso, manterConectado) {
    const { data } = await api.post("/auth/login", { email, senha, acesso, manter_conectado: manterConectado });
    guardar(data, manterConectado);
  }

  async function cadastrar(dados) {
    const { data } = await api.post("/auth/cadastro", dados);
    guardar(data); // já entra logado, com perfil aluno
  }

  function sair() {
    apagarToken();
    setAviso("");
    setUsuario(null);
  }

  return (
    <AuthContext.Provider value={{ usuario, carregando, semConexao, aviso, fotoUrl, verificar, entrar, cadastrar, sair, atualizarUsuario, trocarToken,
      entrarComToken: guardar }}>
      {children}
    </AuthContext.Provider>
  );
}
