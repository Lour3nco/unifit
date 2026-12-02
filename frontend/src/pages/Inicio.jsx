import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { mensagemErro } from "../api";
import { useAuth } from "../auth.jsx";

const STATUS = { pago: "Pago", paga: "Pago", pendente: "Pendente", atrasado: "Em atraso", atrasada: "Em atraso",
  ativa: "Ativa", ativo: "Ativa", vencida: "Vencida", cancelada: "Cancelada" };
const rotuloStatus = (s) => STATUS[s] || (s ? s.charAt(0).toUpperCase() + s.slice(1) : "—");

const data = (v) => (v ? new Date(String(v).length <= 10 ? `${v}T00:00:00` : v).toLocaleDateString("pt-BR") : "—");
const dataHora = (v) => (v ? new Date(v).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "—");
const moeda = (v) => (v === null || v === undefined ? "—" : Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" }));

/** Tela inicial do aluno: plano, cobrança e check-ins. Os dados pessoais ficam em "Meu perfil". */
export default function Inicio() {
  const { usuario } = useAuth();
  const navegar = useNavigate();
  const [r, setR] = useState(null);
  const [erro, setErro] = useState("");

  useEffect(() => {
    api.get("/meu/resumo").then((x) => setR(x.data)).catch((e) => setErro(mensagemErro(e)));
  }, []);

  if (erro) return <div className="ph">{erro}</div>;
  if (!r) return <div className="ph">Carregando seus dados...</div>;

  // cobrança realmente em aberto (pendente/atrasada)
  const emAberto = [...r.pagamentos].reverse().find((p) => ["pendente", "atrasado", "atrasada"].includes(p.status));
  // sem nada em aberto: mostramos a renovação a vencer no fim da matrícula (só exibição, não cria cobrança)
  const m = r.matricula;
  const hojeStr = new Date().toLocaleDateString("sv-SE");
  const renovacao = !emAberto && m && m.status === "ativa" && m.fim
    ? { valor: m.valor, vencimento: m.fim, vencida: String(m.fim).slice(0, 10) < hojeStr }
    : null;

  return (
    <>
      <p className="boasvindas">Olá, {usuario.nome.split(" ")[0]}.</p>

      {!r.vinculado && (
        <div className="aviso aviso-vencimento" role="status">
          <div>Complete seus dados em “Meu perfil” para liberar check-in, pagamentos e treinos.</div>
          <button className="btn-sec" type="button" onClick={() => navegar("/perfil")}>Abrir meu perfil</button>
        </div>
      )}

      <div className="kpis">
        <div className="kpi"><small>Plano</small><strong>{r.matricula?.plano || "—"}</strong>
          {r.matricula && <em><span className={`chip ${r.matricula.status}`}>{rotuloStatus(r.matricula.status)}</span></em>}</div>
        <div className="kpi"><small>Matrícula válida até</small><strong>{data(r.matricula?.fim)}</strong></div>
        <div className="kpi"><small>Próximo pagamento</small>
          <strong>{emAberto ? moeda(emAberto.valor) : renovacao ? moeda(renovacao.valor) : "Em dia"}</strong>
          {emAberto
            ? <em className={emAberto.status.startsWith("atras") ? "down" : ""}>vence em {data(emAberto.vencimento)}</em>
            : renovacao && <em className={renovacao.vencida ? "down" : ""}>{renovacao.vencida ? "venceu em" : "a vencer em"} {data(renovacao.vencimento)}</em>}</div>
        <div className="kpi"><small>Check-ins em 30 dias</small><strong>{r.checkins.ultimos_30_dias}</strong></div>
      </div>

      <div className="grid">
        <section className="card">
          <h3>Pagamentos</h3>
          <div className="tablewrap">
            <table className="t">
              <thead><tr><th>Vencimento</th><th>Valor</th><th>Pago em</th><th>Situação</th></tr></thead>
              <tbody>
                {r.pagamentos.map((p, i) => (
                  <tr key={i}><td>{data(p.vencimento)}</td><td>{moeda(p.valor)}</td><td>{data(p.pago_em)}</td>
                    <td><span className={`chip ${p.status}`}>{rotuloStatus(p.status)}</span></td></tr>
                ))}
                {r.pagamentos.length === 0 && <tr><td colSpan="4" className="vazio">Nenhum pagamento registrado.</td></tr>}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card">
          <h3>Histórico de check-ins</h3>
          <ul className="lista">
            {r.checkins.recentes.map((c, i) => <li key={i}>{dataHora(c)}</li>)}
            {r.checkins.recentes.length === 0 && <li className="vazio">Nenhum check-in ainda.</li>}
          </ul>
        </section>
      </div>

    </>
  );
}

