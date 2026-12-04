import { useEffect, useState } from "react";
import api, { mensagemErro } from "../api";
import Paginacao from "../components/Paginacao.jsx";
import { dataHora } from "../formato";

const POR_PAGINA = 25;
const SEM_FILTRO = { usuario_id: "", acao: "", de: "", ate: "" };

/** Quem fez o quê nas operações sensíveis (mensalidades, matrículas, planos e usuários). Só administrador. */
export default function Auditoria() {
  const [opcoes, setOpcoes] = useState({ acoes: [], usuarios: [] });
  const [filtro, setFiltro] = useState(SEM_FILTRO);
  const [pagina, setPagina] = useState(1);
  const [r, setR] = useState(null);
  const [erro, setErro] = useState("");

  useEffect(() => {
    api.get("/auditoria/opcoes").then((x) => setOpcoes(x.data)).catch((e) => setErro(mensagemErro(e)));
  }, []);

  useEffect(() => { setPagina(1); }, [filtro]);
  useEffect(() => {
    const params = { ...Object.fromEntries(Object.entries(filtro).filter(([, v]) => v)), pagina, por_pagina: POR_PAGINA };
    api.get("/auditoria", { params })
      .then((x) => { setErro(""); setR(x.data); })
      .catch((e) => setErro(mensagemErro(e)));
  }, [filtro, pagina]);

  const mudar = (campo) => (e) => setFiltro({ ...filtro, [campo]: e.target.value });
  const filtrando = Object.values(filtro).some(Boolean);

  return (
    <section className="card">
      <div className="toolbar">
        <select value={filtro.usuario_id} onChange={mudar("usuario_id")} aria-label="Filtrar por usuário">
          <option value="">Todos os usuários</option>
          {opcoes.usuarios.map((u) => <option key={u.id} value={u.id}>{u.nome}</option>)}
        </select>
        <select value={filtro.acao} onChange={mudar("acao")} aria-label="Filtrar por ação">
          <option value="">Todas as ações</option>
          {opcoes.acoes.map((a) => <option key={a.codigo} value={a.codigo}>{a.rotulo}</option>)}
        </select>
        <label className="inline">De <input type="date" value={filtro.de} onChange={mudar("de")} max={filtro.ate || undefined} /></label>
        <label className="inline">Até <input type="date" value={filtro.ate} onChange={mudar("ate")} min={filtro.de || undefined} /></label>
        {filtrando && <button className="btn-sec" type="button" onClick={() => setFiltro(SEM_FILTRO)}>Limpar filtros</button>}
      </div>
      <div className="err" role="alert">{erro}</div>
      {!r ? <p className="hint">Carregando...</p> : (
        <div className="tablewrap">
          <table className="t">
            <thead><tr><th>Quando</th><th>Quem</th><th>Ação</th><th>Registro</th><th>Detalhe</th></tr></thead>
            <tbody>
              {r.itens.map((i) => (
                <tr key={i.id}>
                  <td>{dataHora(i.em)}</td>
                  <td>{i.usuario}</td>
                  <td>{i.acao_rotulo}</td>
                  <td>{i.entidade ? `${i.entidade} nº ${i.entidade_id}` : i.entidade_id}</td>
                  <td>{i.detalhe || "—"}</td>
                </tr>
              ))}
              {r.itens.length === 0 && (
                <tr><td colSpan="5" className="vazio">{filtrando ? "Nada registrado com esses filtros." : "Nenhuma ação registrada ainda."}</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
      {r && <Paginacao pagina={r.pagina} porPagina={r.por_pagina} total={r.total} rotulo="registros" onMudar={setPagina} />}
    </section>
  );
}
