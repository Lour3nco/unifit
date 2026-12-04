import { useEffect, useState } from "react";
import api, { baixarArquivo, mensagemErro } from "../api";
import Paginacao from "../components/Paginacao.jsx";
import { data, dataHora, moeda } from "../formato";

const FILTROS = [["", "Todas"], ["informado", "Informadas pelo aluno"], ["pendente", "Pendentes"], ["atrasado", "Em atraso"],
  ["pago", "Pagas"], ["cancelado", "Canceladas"]];
const ROTULO = { pendente: "Pendente", atrasado: "Em atraso", pago: "Pago", cancelado: "Cancelado" };
const FORMAS = [["dinheiro", "Dinheiro"], ["pix", "Pix"], ["cartao", "Cartão de crédito"], ["boleto", "Boleto"]];
// o informe do aluno vem com o nome da forma ("Pix"); a baixa usa a chave ("pix")
const POR_PAGINA = 20;
const formaDoInforme = (nome) => (FORMAS.find(([, n]) => n === nome) || FORMAS[0])[0];

export default function Financeiro() {
  const [situacao, setSituacao] = useState("");
  const [mes, setMes] = useState("");
  const [busca, setBusca] = useState("");
  const [r, setR] = useState(null);
  const [erro, setErro] = useState("");
  const [msg, setMsg] = useState("");
  const [recebendo, setRecebendo] = useState(null); // id da mensalidade com a forma de pagamento aberta
  const [forma, setForma] = useState("dinheiro");
  const [historico, setHistorico] = useState(null); // mensalidade com o histórico (auditoria) aberto
  const [pagina, setPagina] = useState(1);

  const carregar = () => api.get("/pagamentos", { params: { situacao, mes, busca, pagina, por_pagina: POR_PAGINA } })
    .then((x) => setR(x.data)).catch((e) => setErro(mensagemErro(e)));

  useEffect(() => { setPagina(1); }, [situacao, mes, busca]);
  useEffect(() => {
    const id = setTimeout(carregar, 300);
    return () => clearTimeout(id);
  }, [situacao, mes, busca, pagina]);

  async function exportar() {
    setErro("");
    try {
      await baixarArquivo("/pagamentos/exportar.csv", { situacao, mes, busca }, "financeiro-unifit.csv");
    } catch (e) {
      setErro(mensagemErro(e));
    }
  }

  async function acao(fn) {
    setErro(""); setMsg("");
    try {
      const { data: x } = await fn();
      setMsg(x.mensagem);
      setRecebendo(null);
      carregar();
    } catch (e) {
      setErro(mensagemErro(e));
    }
  }

  const s = r?.resumo;

  return (
    <>
      <div className="kpis">
        <div className="kpi"><small>Recebido no mês</small><strong>{s ? moeda(s.recebido_mes) : "—"}</strong></div>
        <div className="kpi"><small>A receber</small><strong>{s ? moeda(s.a_receber) : "—"}</strong>
          {s?.qtd_informados > 0 && (
            <em><button type="button" className="linkbtn" onClick={() => setSituacao("informado")}>
              {s.qtd_informados} pagamento(s) para confirmar</button></em>
          )}</div>
        <div className="kpi"><small>Em atraso</small><strong>{s ? moeda(s.em_atraso) : "—"}</strong>
          {s?.qtd_atraso > 0 && <em className="down">{s.qtd_atraso} mensalidade(s)</em>}</div>
      </div>

      <section className="card" style={{ marginTop: 14 }}>
        <div className="card-topo">
          <h3 style={{ margin: 0 }}>Mensalidades</h3>
          <button className="btn-sec" type="button" onClick={exportar} disabled={!r}
            title="Exporta todas as mensalidades do filtro, não só a página aberta">Exportar CSV</button>
        </div>
        <div className="toolbar">
          <select value={situacao} onChange={(e) => setSituacao(e.target.value)} aria-label="Filtrar por situação">
            {FILTROS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}
          </select>
          <input type="month" value={mes} onChange={(e) => setMes(e.target.value)} aria-label="Mês de vencimento" />
          <input type="search" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Nome do aluno" aria-label="Buscar aluno" />
        </div>
        <div className="err" role="alert">{erro}</div>
        {msg && <div className="okmsg" role="status" style={{ marginBottom: 8 }}>{msg}</div>}
        <div className="tablewrap">
          <table className="t">
            <thead><tr><th>Aluno</th><th>Plano</th><th>Vencimento</th><th>Valor</th><th>Situação</th><th>Pago em</th><th></th></tr></thead>
            <tbody>
              {(r?.itens || []).map((p) => {
                const aberto = p.status === "pendente" || p.status === "atrasado";
                return (
                  <tr key={p.id}>
                    <td>{p.aluno}</td><td>{p.plano}</td><td>{data(p.data_vencimento)}</td><td>{moeda(p.valor)}</td>
                    <td><span className={`chip ${p.status}`}>{ROTULO[p.status] || p.status}</span>
                      {aberto && p.informado_em && (
                        <small className="hint" style={{ display: "block" }}>
                          Aluno informou {p.informado_forma} em {dataHora(p.informado_em)}</small>
                      )}</td>
                    <td>{p.data_pagamento ? `${data(p.data_pagamento)} · ${p.forma_pagamento || ""}` : "—"}</td>
                    <td>
                      {aberto && recebendo !== p.id && (
                        <div className="acoes">
                          <button className="btn compacto" type="button"
                            onClick={() => { setRecebendo(p.id); setForma(formaDoInforme(p.informado_forma)); }}>
                            {p.informado_em ? "Confirmar" : "Receber"}</button>
                          {p.informado_em && (
                            <button className="btn-sec" type="button"
                              onClick={() => window.confirm(`Recusar o pagamento informado por ${p.aluno}? A mensalidade continua em aberto.`)
                                && acao(() => api.post(`/pagamentos/${p.id}/recusar-informe`))}>
                              Recusar
                            </button>
                          )}
                          <button className="btn-sec perigo" type="button"
                            onClick={() => window.confirm(`Cancelar a mensalidade de ${p.aluno}? Se for a do período atual, o aluno fica sem acesso pelo app (check-in e aulas) até a cobrança ser reaberta ou uma nova matrícula ser feita.`) && acao(() => api.post(`/pagamentos/${p.id}/cancelar`))}>
                            Cancelar
                          </button>
                        </div>
                      )}
                      {(p.status === "pago" || p.status === "cancelado") && (
                        <button className="btn-sec" type="button"
                          onClick={() => window.confirm(p.status === "pago"
                            ? `Reabrir a mensalidade de ${p.aluno}? A baixa (${p.forma_pagamento || "pagamento"}) será desfeita e ela volta a ser cobrada.`
                            : `Reabrir a mensalidade cancelada de ${p.aluno}? Ela volta a ser cobrada.`)
                            && acao(() => api.post(`/pagamentos/${p.id}/reabrir`))}>
                          Reabrir
                        </button>
                      )}
                      {recebendo === p.id && (
                        <div className="acoes">
                          <select className="compacto" value={forma} onChange={(e) => setForma(e.target.value)} aria-label="Forma de pagamento">
                            {FORMAS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}
                          </select>
                          <button className="btn compacto" type="button" onClick={() => acao(() => api.post(`/pagamentos/${p.id}/baixa`, { forma }))}>Confirmar</button>
                          <button className="btn-sec" type="button" onClick={() => setRecebendo(null)}>Voltar</button>
                        </div>
                      )}
                      <button className="linkbtn historico-link" type="button" onClick={() => setHistorico(p)}>Histórico</button>
                    </td>
                  </tr>
                );
              })}
              {r && r.itens.length === 0 && <tr><td colSpan="7" className="vazio">Nenhuma mensalidade neste filtro.</td></tr>}
            </tbody>
          </table>
        </div>
        {r && <Paginacao pagina={r.pagina} porPagina={r.por_pagina} total={r.total} rotulo="mensalidades" onMudar={setPagina} />}
        <p className="hint">Sem integração com banco ou maquininha: confira o recebimento antes de confirmar um pagamento informado pelo aluno.</p>
      </section>
      {historico && <ModalHistorico pagamento={historico} onFechar={() => setHistorico(null)} />}
    </>
  );
}

const ACOES = {
  "pagamento.baixa": "Deu baixa", "pagamento.reabrir": "Reabriu",
  "pagamento.recusar_informe": "Recusou o pagamento informado", "pagamento.cancelar": "Cancelou",
};

/** Quem mexeu na mensalidade e quando (auditoria do financeiro). */
function ModalHistorico({ pagamento, onFechar }) {
  const [itens, setItens] = useState(null);
  const [erro, setErro] = useState("");
  useEffect(() => {
    api.get(`/pagamentos/${pagamento.id}/historico`).then((r) => setItens(r.data)).catch((e) => setErro(mensagemErro(e)));
  }, [pagamento.id]);

  return (
    <div className="modal-bg" onClick={onFechar}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-topo">
          <div>
            <h3>Histórico da mensalidade</h3>
            <p className="hint">{pagamento.aluno} · vencimento {data(pagamento.data_vencimento)} · {moeda(pagamento.valor)}</p>
          </div>
          <button className="modal-fechar" onClick={onFechar} aria-label="Fechar">×</button>
        </div>
        <div className="err" role="alert">{erro}</div>
        {!itens ? <p className="hint">Carregando...</p> : itens.length === 0 ? (
          <p className="hint">Nenhuma ação da equipe registrada nesta mensalidade.</p>
        ) : (
          <ul className="lista">
            {itens.map((h, i) => (
              <li key={i}>
                <strong>{ACOES[h.acao] || h.acao}</strong> · {h.usuario} · {dataHora(h.em)}
                {h.detalhe && <small className="hint"> · {h.detalhe}</small>}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
