import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import api, { baixarArquivo, mensagemErro } from "../api";
import { useAuth } from "../auth.jsx";
import PageHeader from "../components/PageHeader.jsx";
import Paginacao from "../components/Paginacao.jsx";
import { cpfMascara, data, dataHora, hojeISO, moeda, numeroOuNulo } from "../formato";

const VAZIO = { nome: "", email: "", cpf: "", data_nascimento: "", sexo: "", telefone: "", altura_cm: "", peso_kg: "" };
const paraForm = (a) => ({
  nome: a.nome || "", email: a.email || "", cpf: cpfMascara(a.cpf),
  data_nascimento: a.data_nascimento ? String(a.data_nascimento).slice(0, 10) : "",
  sexo: (a.sexo || "").trim(), telefone: a.telefone || "", altura_cm: a.altura_cm ?? "", peso_kg: a.peso_kg ?? "",
});

const iniciais = (nome) => (nome || "?").trim().split(/\s+/).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
// a situação (categoria) vem calculada do servidor, que também filtra e pagina por ela
const ROTULO = { ativo: "Ativo", pendente: "Pendente", inativo: "Inativo" };
const FILTROS = [["", "Todos", "todos"], ["ativo", "Ativos", "ativo"], ["pendente", "Pendentes", "pendente"],
  ["inativo", "Inativos", "inativo"]];
const POR_PAGINA = 10;

export default function Alunos() {
  const { usuario } = useAuth();
  const podeEditar = ["administrador", "recepcao"].includes(usuario.perfil);
  // atalhos do Dashboard: chegam com o texto da busca ou pedindo o formulário de novo aluno
  const { state: atalho, pathname } = useLocation();
  const navegar = useNavigate();
  const [busca, setBusca] = useState(atalho?.busca || "");
  const [situacao, setSituacao] = useState("");
  const [pagina, setPagina] = useState(1);
  const [r, setR] = useState(null); // { itens, total, pagina, por_pagina, contagem }
  const [erro, setErro] = useState("");
  const [editando, setEditando] = useState(atalho?.novoAluno && podeEditar ? "novo" : null);
  useEffect(() => { // recarregar a página não repete o atalho
    if (atalho) navegar(pathname, { replace: true, state: null });
  }, []);

  const carregar = () => api.get("/alunos", { params: { busca, situacao, pagina, por_pagina: POR_PAGINA } })
    .then((x) => { setErro(""); setR(x.data); }).catch((e) => setErro(mensagemErro(e)));

  useEffect(() => { setPagina(1); }, [busca, situacao]);
  useEffect(() => { // espera parar de digitar antes de buscar
    const id = setTimeout(carregar, 300);
    return () => clearTimeout(id);
  }, [busca, situacao, pagina]);

  function salvo() {
    setEditando(null);
    carregar(); // a situação e a ordem do aluno salvo vêm do servidor
  }

  async function exportar() {
    setErro("");
    try {
      await baixarArquivo("/alunos/exportar.csv", { busca, situacao }, "alunos-unifit.csv");
    } catch (e) {
      setErro(mensagemErro(e));
    }
  }

  const alunoEditado = r?.itens.find((a) => a.id === editando);

  return (
    <>
      <PageHeader eyebrow={`Cadastro${r ? ` · ${r.contagem.ativo} ativos` : ""}`} title="Alunos">
        <button className="btn-sec" type="button" onClick={exportar} disabled={!r}
          title="Exporta todos os alunos da busca e do filtro, não só a página aberta">Exportar CSV</button>
        {podeEditar && <button className="btn" type="button" onClick={() => setEditando("novo")}>+ Novo aluno</button>}
      </PageHeader>

      {editando !== null && (
        <FormAluno key={editando} aluno={alunoEditado} onSalvo={salvo} onCancelar={() => setEditando(null)} />
      )}

      <div className="toolbar">
        <div className="searchbox" style={{ flex: "1 1 280px" }}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" /></svg>
          <input type="search" value={busca} onChange={(e) => setBusca(e.target.value)}
            placeholder="Buscar por nome, e-mail, CPF ou matrícula" aria-label="Buscar aluno" />
        </div>
        <div className="seg" role="tablist" aria-label="Filtrar por situação">
          {FILTROS.map(([valor, rotulo, chave]) => (
            <button key={chave} role="tab" aria-selected={situacao === valor} onClick={() => setSituacao(valor)}>
              {rotulo}{r ? ` (${r.contagem[chave]})` : ""}
            </button>
          ))}
        </div>
      </div>

      <section className="card">
        <div className="err" role="alert">{erro}</div>
        {!r ? <p className="hint">Carregando...</p> : (
          <div className="tablewrap">
            <table className="t">
              <thead><tr><th>Aluno</th><th>Plano</th><th>Último check-in</th><th>Vencimento</th><th>Status</th><th></th></tr></thead>
              <tbody>
                {r.itens.map((a) => (
                  <tr key={a.id}>
                    <td>
                      <div className="avatar-cel">
                        <span className="avatar-ini">{iniciais(a.nome)}</span>
                        <div>
                          <div className="nome">{a.nome}{a.na_academia && <span className="chip ativa" style={{ marginLeft: 8 }}>Na academia</span>}</div>
                          <div className="sub">{a.email || (a.cpf ? cpfMascara(a.cpf) : `Matrícula ${a.numero_matricula}`)}</div>
                        </div>
                      </div>
                    </td>
                    <td>{a.plano || "—"}</td>
                    <td>{a.ultimo_checkin ? dataHora(a.ultimo_checkin) : "—"}</td>
                    <td>{a.matricula_fim ? data(a.matricula_fim) : "—"}</td>
                    <td><span className={`chip ${a.categoria}`}>{ROTULO[a.categoria]}</span></td>
                    <td style={{ textAlign: "right" }}>
                      {podeEditar && <button type="button" className="rowmenu" aria-label={`Editar ${a.nome}`} onClick={() => setEditando(a.id)}>•••</button>}
                    </td>
                  </tr>
                ))}
                {r.itens.length === 0 && <tr><td colSpan="6" className="vazio">Nenhum aluno encontrado.</td></tr>}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {r && <Paginacao pagina={r.pagina} porPagina={r.por_pagina} total={r.total} rotulo="alunos" onMudar={setPagina} />}
    </>
  );
}

function FormAluno({ aluno, onSalvo, onCancelar }) {
  const [f, setF] = useState(() => (aluno ? paraForm(aluno) : VAZIO));
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [planos, setPlanos] = useState([]);
  const [matricula, setMatricula] = useState({ plano_id: "", data_inicio: hojeISO() });
  const mudar = (campo, filtro = (v) => v) => (e) => setF({ ...f, [campo]: filtro(e.target.value) });

  useEffect(() => {
    if (!aluno) api.get("/planos").then((r) => setPlanos(r.data.filter((p) => p.ativo))).catch(() => {});
  }, [aluno]);

  async function salvar(e) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    const corpo = {
      nome: f.nome.trim(), email: f.email.trim() || null, cpf: f.cpf || null, data_nascimento: f.data_nascimento || null,
      sexo: f.sexo || null, telefone: f.telefone || null, altura_cm: numeroOuNulo(f.altura_cm), peso_kg: numeroOuNulo(f.peso_kg),
    };
    try {
      const { data: salvo } = aluno ? await api.put(`/alunos/${aluno.id}`, corpo)
        : await api.post("/alunos", { ...corpo, plano_id: Number(matricula.plano_id), data_inicio: matricula.data_inicio });
      onSalvo(salvo);
    } catch (err) {
      setErro(mensagemErro(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section className="card" style={{ marginBottom: 16 }}>
      <h3>{aluno ? `Editar ${aluno.nome} · matrícula ${aluno.numero_matricula}` : "Novo aluno"}</h3>
      <form className="form-row" onSubmit={salvar}>
        <label>Nome completo<input value={f.nome} onChange={mudar("nome")} maxLength={120} required /></label>
        <label>E-mail<input type="email" value={f.email} onChange={mudar("email")} maxLength={150} /></label>
        <label>CPF<input value={f.cpf} onChange={mudar("cpf", cpfMascara)} inputMode="numeric" placeholder="000.000.000-00" /></label>
        <label>Data de nascimento<input type="date" value={f.data_nascimento} onChange={mudar("data_nascimento")} max={hojeISO()} /></label>
        <label>Sexo
          <select value={f.sexo} onChange={mudar("sexo")}>
            <option value="">Não informado</option><option value="M">Masculino</option>
            <option value="F">Feminino</option><option value="O">Outro</option>
          </select>
        </label>
        <label>Telefone<input type="tel" value={f.telefone} onChange={mudar("telefone")} maxLength={20} /></label>
        <label>Altura (cm)<input type="number" value={f.altura_cm} onChange={mudar("altura_cm")} min="50" max="260" step="0.5" /></label>
        <label>Peso (kg)<input type="number" value={f.peso_kg} onChange={mudar("peso_kg")} min="20" max="400" step="0.1" /></label>
        {!aluno && (
          <>
            <label>Plano
              <select value={matricula.plano_id} onChange={(e) => setMatricula({ ...matricula, plano_id: e.target.value })} required>
                <option value="">Escolha...</option>
                {planos.map((p) => <option key={p.id} value={p.id}>{p.nome} · {moeda(p.valor)}</option>)}
              </select>
            </label>
            <label>Início do plano
              <input type="date" value={matricula.data_inicio} onChange={(e) => setMatricula({ ...matricula, data_inicio: e.target.value })} required />
            </label>
          </>
        )}
        <div className="acoes">
          <button className="btn" type="submit" disabled={enviando}>{enviando ? "Salvando..." : "Salvar"}</button>
          <button className="btn-sec" type="button" onClick={onCancelar}>Cancelar</button>
        </div>
      </form>
      <div className="err" role="alert">{erro}</div>
      {!aluno && <p className="hint">O número de matrícula é gerado ao salvar, junto com a primeira mensalidade do plano.
        Se o aluno criar uma conta no app com o mesmo e-mail, ela é ligada a este cadastro.</p>}
    </section>
  );
}
