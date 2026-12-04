import { useEffect, useRef, useState } from "react";
import api, { mensagemErro } from "../api";
import { data, dataHora, hojeISO } from "../formato";

const situacao = (chave) => {
  if (!chave.ativo) return ["inativo", "Revogada"];
  if (chave.expira_em && new Date(chave.expira_em) < new Date()) return ["atrasado", "Expirada"];
  return ["ativo", "Ativa"];
};

/**
 * Chaves de API do próprio usuário (tela Meu perfil). Uma chave age com o perfil do dono, pelo cabeçalho
 * X-API-Key. A chave completa só existe na criação: a API guarda apenas o SHA-256 e a lista mostra o começo.
 */
export default function ChavesApi() {
  const [chaves, setChaves] = useState(null);
  const [nome, setNome] = useState("");
  const [expiraEm, setExpiraEm] = useState("");
  const [criada, setCriada] = useState(null); // { nome, chave }: mostrada uma única vez
  const [erro, setErro] = useState("");
  const [msg, setMsg] = useState("");
  const [enviando, setEnviando] = useState(false);

  const carregar = () => api.get("/minhas-chaves").then((r) => setChaves(r.data)).catch((e) => setErro(mensagemErro(e)));
  useEffect(() => { carregar(); }, []);

  async function criar(e) {
    e.preventDefault();
    setErro(""); setMsg(""); setEnviando(true);
    try {
      const { data: nova } = await api.post("/minhas-chaves", { nome: nome.trim(), expira_em: expiraEm || null });
      setCriada({ nome: nova.nome, chave: nova.chave });
      setNome(""); setExpiraEm("");
      carregar();
    } catch (err) {
      setErro(mensagemErro(err));
    } finally {
      setEnviando(false);
    }
  }

  async function revogar(chave) {
    if (!window.confirm(`Revogar a chave "${chave.nome}"? Os sistemas que a usam deixam de acessar a API na hora.`)) return;
    setErro(""); setMsg("");
    try {
      await api.delete(`/minhas-chaves/${chave.id}`);
      setMsg(`Chave "${chave.nome}" revogada.`);
      carregar();
    } catch (err) {
      setErro(mensagemErro(err));
    }
  }

  return (
    <section className="card" style={{ marginTop: 16 }}>
      <h3>Chaves de API</h3>
      <p className="hint" style={{ marginTop: 0 }}>
        Para integrar outro sistema (SoapUI, Postman, planilhas, scripts) sem login: envie a chave no cabeçalho
        <code> X-API-Key</code>. Ela tem as mesmas permissões que a sua conta, então guarde-a como uma senha.
        Trocar a senha revoga todas as chaves.
      </p>

      {criada && <ChaveCriada {...criada} onFechar={() => setCriada(null)} />}

      <form className="form-row" onSubmit={criar}>
        <label>Nome da chave
          <input value={nome} onChange={(e) => setNome(e.target.value)} minLength={2} maxLength={80} required
            placeholder="Ex.: SoapUI do financeiro" />
        </label>
        <label>Expira em (opcional)
          <input type="date" value={expiraEm} onChange={(e) => setExpiraEm(e.target.value)} min={hojeISO()} />
        </label>
        <button className="btn" type="submit" disabled={enviando}>{enviando ? "Criando..." : "Criar chave"}</button>
      </form>
      <div className="err" role="alert">{erro}</div>
      {msg && <div className="okmsg" role="status">{msg}</div>}

      <div className="tablewrap" style={{ marginTop: 12 }}>
        <table className="t">
          <thead><tr><th>Nome</th><th>Começo da chave</th><th>Criada em</th><th>Último uso</th><th>Expira em</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            {(chaves || []).map((c) => {
              const [classe, rotulo] = situacao(c);
              return (
                <tr key={c.id}>
                  <td>{c.nome}</td>
                  <td><code>{c.prefixo}…</code></td>
                  <td>{dataHora(c.criado_em)}</td>
                  <td>{c.ultimo_uso_em ? dataHora(c.ultimo_uso_em) : "Nunca"}</td>
                  <td>{c.expira_em ? data(c.expira_em) : "Não expira"}</td>
                  <td><span className={`chip ${classe}`}>{rotulo}</span></td>
                  <td><button className="btn-sec perigo" type="button" onClick={() => revogar(c)}>Revogar</button></td>
                </tr>
              );
            })}
            {chaves && chaves.length === 0 && <tr><td colSpan="7" className="vazio">Nenhuma chave criada.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  );
}

/** A chave completa, que só aparece agora: depois disso não há como vê-la de novo. */
function ChaveCriada({ nome, chave, onFechar }) {
  const campo = useRef(null);
  const [copiada, setCopiada] = useState("");

  async function copiar() {
    try {
      await navigator.clipboard.writeText(chave);
      setCopiada("Copiada.");
    } catch {
      // fora de HTTPS/localhost o navegador bloqueia a área de transferência: seleciona para o Ctrl+C
      campo.current?.select();
      setCopiada("Selecionada: tecle Ctrl+C para copiar.");
    }
  }

  return (
    <div className="aviso chave-criada" role="status">
      <strong>Chave "{nome}" criada. Copie agora: ela não será mostrada de novo.</strong>
      <div className="chave-linha">
        <input ref={campo} readOnly value={chave} aria-label="Chave de API criada" onFocus={(e) => e.target.select()} />
        <button className="btn" type="button" onClick={copiar}>Copiar</button>
        <button className="btn-sec" type="button" onClick={onFechar}>Já copiei</button>
      </div>
      {copiada && <small>{copiada}</small>}
    </div>
  );
}
