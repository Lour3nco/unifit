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

  /** Com verificação em duas etapas, devolve { desafio } e a sessão só abre em entrarComCodigo. */
  async function entrar(email, senha, acesso, manterConectado) {
    const { data } = await api.post("/auth/login", { email, senha, acesso, manter_conectado: manterConectado });
    if (data.requer_2fa) return { desafio: data.desafio };
    guardar(data, manterConectado);
    return {};
  }

  async function entrarComCodigo(desafio, codigo, manterConectado) {
    const { data } = await api.post("/auth/login/2fa", { desafio, codigo });
    guardar(data, manterConectado);
  }

  async function cadastrar(dados) {
    const { data } = await api.post("/auth/cadastro", dados);
    guardar(data); // já entra logado, com perfil aluno
  }

  function limparSessao() {
    apagarToken();
    setAviso("");
    setUsuario(null);
  }

  // avisa o servidor para o token deixar de valer na hora; sem resposta (offline), sai do mesmo jeito
  function sair() {
    // o cabeçalho vai já montado: o interceptor do axios roda depois, quando o token já foi apagado
    const token = lerToken();
    if (token) api.post("/auth/sair", null, { headers: { Authorization: `Bearer ${token}` } }).catch(() => {});
    limparSessao();
  }

  async function sairDeTodos() {
    await api.post("/auth/sair-de-todos");
    limparSessao();
  }

  return (
    <AuthContext.Provider value={{ usuario, carregando, semConexao, aviso, fotoUrl, verificar, entrar, entrarComCodigo,
      cadastrar, sair, sairDeTodos, atualizarUsuario, trocarToken, entrarComToken: guardar }}>
      {children}
    </AuthContext.Provider>
  );
}
