import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { mensagemErro } from "../api";
import { useAuth } from "../auth.jsx";
import ChavesApi from "../components/ChavesApi.jsx";
import { Avatar } from "../components/Sidebar.jsx";
import { cpfMascara, hojeISO, numeroOuNulo, telefoneMascara } from "../formato";

const PERFIS = { administrador: "Administrador", recepcao: "Recepção", instrutor: "Instrutor", aluno: "Aluno" };
const FOTO_TIPOS = ["image/jpeg", "image/png", "image/webp"];
const FOTO_MAX = 2 * 1024 * 1024;

/** Tela "Meu perfil" (todos os perfis): foto, dados pessoais, e-mail de acesso, senha e sair. */
export default function Perfil() {
  const [p, setP] = useState(null);
  const [erro, setErro] = useState("");

  const carregar = () => api.get("/perfil").then((r) => setP(r.data)).catch((e) => setErro(mensagemErro(e)));
  useEffect(() => { carregar(); }, []);

  if (!p) return <div className="ph">{erro || "Carregando seu perfil..."}</div>;
  return (
    <>
      <Foto p={p} />
      {/* cartões repartidos para as duas colunas terminarem perto uma da outra (antes a direita levava 4) */}
      <div className="grid perfil-grid">
        <div className="perfil-col">
          <Dados p={p} onSalvo={setP} />
          <Senha />
        </div>
        <div className="perfil-col">
          <Email p={p} onPedido={(email) => setP({ ...p, email_pendente: email })} />
          <DoisFatores p={p} onMudou={(ligada) => setP({ ...p, dois_fatores: ligada })} />
          <Sessao />
        </div>
      </div>
      {p.perfil !== "aluno" && <ChavesApi />}{/* integração é coisa da equipe; a API também barra o aluno */}
    </>
  );
}

function useEnvio() {
  const [erro, setErro] = useState("");
  const [ok, setOk] = useState("");
  const [enviando, setEnviando] = useState(false);
  async function executar(fn) {
    setErro(""); setOk("");
    setEnviando(true);
    try {
      return await fn();
    } catch (e) {
      setErro(mensagemErro(e));
      return null;
    } finally {
      setEnviando(false);
    }
  }
  return { erro, ok, setOk, setErro, enviando, executar };
}

function Mensagens({ erro, ok }) {
  return (
    <>
      <div className="err" role="alert">{erro}</div>
      {ok && <div className="okmsg" role="status">{ok}</div>}
    </>
  );
}

// ---------------------------------------------------------------- foto

function Foto({ p }) {
  const { usuario, atualizarUsuario } = useAuth();
  const arquivo = useRef(null);
  const { erro, ok, setOk, setErro, enviando, executar } = useEnvio();

  async function escolher(e) {
    const f = e.target.files?.[0];
    e.target.value = ""; // permite escolher o mesmo arquivo de novo
    if (!f) return;
    if (!FOTO_TIPOS.includes(f.type)) return setErro("Envie uma foto JPG, PNG ou WebP.");
    if (f.size > FOTO_MAX) return setErro("A foto pode ter no máximo 2 MB.");
    const corpo = new FormData();
    corpo.append("foto", f);
    const r = await executar(() => api.put("/perfil/foto", corpo));
    if (r) { atualizarUsuario({ foto_versao: r.data.foto_versao }); setOk(r.data.mensagem); }
  }

  async function remover() {
    if (!window.confirm("Remover sua foto de perfil?")) return;
    const r = await executar(() => api.delete("/perfil/foto"));
    if (r) { atualizarUsuario({ foto_versao: null }); setOk(r.data.mensagem); }
  }

  return (
    <section className="card perfil-topo">
      <Avatar className="avatar-grande" />
      <div className="perfil-info">
        <strong>{usuario.nome}</strong>
        <span className="chip">{PERFIS[p.perfil] || p.perfil}</span>
        <small>{p.email}</small>
        <div className="perfil-acoes">
          <button className="btn" type="button" disabled={enviando} onClick={() => arquivo.current?.click()}>
            {enviando ? "Enviando..." : usuario.foto_versao ? "Trocar foto" : "Adicionar foto"}
          </button>
          {usuario.foto_versao && (
            <button className="btn-sec" type="button" disabled={enviando} onClick={remover}>Remover foto</button>
          )}
          <input ref={arquivo} type="file" accept={FOTO_TIPOS.join(",")} hidden onChange={escolher} />
        </div>
        <small className="dica">JPG, PNG ou WebP, até 2 MB. A foto é recortada em quadrado.</small>
        <Mensagens erro={erro} ok={ok} />
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- dados pessoais

const paraForm = (p) => ({
  nome: p.nome,
  cpf: cpfMascara(p.aluno?.cpf), data_nascimento: p.aluno?.data_nascimento ? String(p.aluno.data_nascimento).slice(0, 10) : "",
  sexo: (p.aluno?.sexo || "").trim(), telefone: telefoneMascara(p.aluno?.telefone),
  altura_cm: p.aluno?.altura_cm ?? "", peso_kg: p.aluno?.peso_kg ?? "",
});

function Dados({ p, onSalvo }) {
  const { atualizarUsuario } = useAuth();
  const aluno = p.perfil === "aluno";
  const cpfFixo = Boolean(p.aluno?.cpf); // CPF já preenchido só muda na recepção
  const [f, setF] = useState(() => paraForm(p));
  const { erro, ok, setOk, enviando, executar } = useEnvio();
  const mudar = (campo, filtro = (v) => v) => (e) => { setOk(""); setF({ ...f, [campo]: filtro(e.target.value) }); };

  const altura = Number(f.altura_cm), peso = Number(f.peso_kg);
  const imc = altura > 0 && peso > 0 ? (peso / (altura / 100) ** 2).toFixed(1) : null;

  async function salvar(e) {
    e.preventDefault();
    const corpo = { nome: f.nome.trim() };
    if (aluno) {
      Object.assign(corpo, {
        cpf: cpfFixo ? null : (f.cpf || null), data_nascimento: f.data_nascimento || null, sexo: f.sexo || null,
        telefone: f.telefone.replace(/\D/g, "") || null,
        altura_cm: numeroOuNulo(f.altura_cm), peso_kg: numeroOuNulo(f.peso_kg),
      });
    }
    const r = await executar(() => api.put("/perfil", corpo));
    if (r) {
      onSalvo(r.data);
      setF(paraForm(r.data));
      atualizarUsuario({ nome: r.data.nome });
      setOk("Dados salvos.");
    }
  }

  return (
    <section className="card">
      <h3>Dados pessoais</h3>
      {aluno && (p.aluno?.numero_matricula || imc) && (
        <dl className="dl" style={{ marginBottom: 16 }}>
          {p.aluno?.numero_matricula && <div><dt>Nº de matrícula</dt><dd>{p.aluno.numero_matricula}</dd></div>}
          {imc && <div><dt>IMC</dt><dd>{imc}</dd></div>}
        </dl>
      )}
      <form className="form-row" onSubmit={salvar}>
        <label>Nome
          <input value={f.nome} onChange={mudar("nome")} minLength={2} maxLength={120} autoComplete="name" required />
        </label>
        {aluno && (
          <>
            <label>CPF
              <input value={f.cpf} onChange={mudar("cpf", cpfMascara)} inputMode="numeric" placeholder="000.000.000-00"
                readOnly={cpfFixo} title={cpfFixo ? "Para corrigir o CPF, procure a recepção." : undefined} />
            </label>
            <label>Data de nascimento
              <input type="date" value={f.data_nascimento} onChange={mudar("data_nascimento")} max={hojeISO()} />
            </label>
            <label>Sexo
              <select value={f.sexo} onChange={mudar("sexo")}>
                <option value="">Não informar</option>
                <option value="M">Masculino</option>
                <option value="F">Feminino</option>
                <option value="O">Outro</option>
              </select>
            </label>
            <label>Telefone
              <input type="tel" value={f.telefone} onChange={mudar("telefone", telefoneMascara)} autoComplete="tel"
                placeholder="(00) 00000-0000" />
            </label>
            <label>Altura (cm)
              <input type="number" value={f.altura_cm} onChange={mudar("altura_cm")} min="50" max="260" step="0.5" inputMode="decimal" />
            </label>
            <label>Peso (kg)
              <input type="number" value={f.peso_kg} onChange={mudar("peso_kg")} min="20" max="400" step="0.1" inputMode="decimal" />
            </label>
          </>
        )}
        <button className="btn" type="submit" disabled={enviando}>{enviando ? "Salvando..." : "Salvar dados"}</button>
      </form>
      {aluno && cpfFixo && <small className="dica">O CPF liga sua conta à ficha da academia: para corrigir, procure a recepção.</small>}
      <Mensagens erro={erro} ok={ok} />
    </section>
  );
}

// ---------------------------------------------------------------- e-mail

function Email({ p, onPedido }) {
  const [novo, setNovo] = useState("");
  const [senha, setSenha] = useState("");
  const { erro, ok, setOk, enviando, executar } = useEnvio();

  async function pedir(e) {
    e.preventDefault();
    const r = await executar(() => api.post("/perfil/email", { novo_email: novo.trim(), senha_atual: senha }));
    if (r) { setOk(r.data.mensagem); setNovo(""); setSenha(""); onPedido(r.data.email_pendente); }
  }

  return (
    <section className="card">
      <h3>E-mail de acesso</h3>
      <p className="perfil-atual">{p.email}</p>
      {p.email_pendente && !ok && (
        <div className="aviso" role="status">
          Aguardando confirmação de <strong>{p.email_pendente}</strong>. Abra o link que enviamos para esse endereço.
        </div>
      )}
      <form className="form-col" onSubmit={pedir}>
        <label>Novo e-mail
          <input type="email" value={novo} onChange={(e) => setNovo(e.target.value)} maxLength={150} autoComplete="email" required />
        </label>
        <label>Senha atual
          <input type="password" value={senha} onChange={(e) => setSenha(e.target.value)} autoComplete="current-password" required />
        </label>
        <button className="btn-sec" type="submit" disabled={enviando}>{enviando ? "Enviando..." : "Trocar e-mail"}</button>
      </form>
      <small className="dica">O e-mail só muda depois que você clicar no link enviado para o novo endereço.</small>
      <Mensagens erro={erro} ok={ok} />
    </section>
  );
}

// ---------------------------------------------------------------- senha

function Senha() {
  const { trocarToken } = useAuth();
  const [f, setF] = useState({ atual: "", nova: "", repetir: "" });
  const { erro, ok, setOk, setErro, enviando, executar } = useEnvio();
  const mudar = (campo) => (e) => setF({ ...f, [campo]: e.target.value });

  async function trocar(e) {
    e.preventDefault();
    if (f.nova.length < 8) return setErro("A nova senha precisa ter pelo menos 8 caracteres.");
    if (f.nova !== f.repetir) return setErro("As senhas novas não conferem.");
    const r = await executar(() => api.post("/perfil/senha", { senha_atual: f.atual, nova_senha: f.nova }));
    if (r) {
      trocarToken(r.data.access_token); // o token antigo deixou de valer; este aparelho segue logado
      setF({ atual: "", nova: "", repetir: "" });
      setOk(r.data.mensagem);
    }
  }

  return (
    <section className="card">
      <h3>Senha</h3>
      <form className="form-col" onSubmit={trocar}>
        <label>Senha atual
          <input type="password" value={f.atual} onChange={mudar("atual")} autoComplete="current-password" required />
        </label>
        <label>Nova senha
          <input type="password" value={f.nova} onChange={mudar("nova")} autoComplete="new-password" minLength={8} maxLength={72} required />
        </label>
        <label>Repita a nova senha
          <input type="password" value={f.repetir} onChange={mudar("repetir")} autoComplete="new-password" required />
        </label>
        <button className="btn-sec" type="submit" disabled={enviando}>{enviando ? "Salvando..." : "Trocar senha"}</button>
      </form>
      <Mensagens erro={erro} ok={ok} />
    </section>
  );
}

// ---------------------------------------------------------------- sessão

function Sessao() {
  const { sair, sairDeTodos } = useAuth();
  const navegar = useNavigate();
  const { erro, enviando, executar } = useEnvio();

  async function encerrarTodas() {
    if (!window.confirm("Encerrar a sessão em todos os aparelhos, inclusive neste?")) return;
    if (await executar(async () => { await sairDeTodos(); return true; })) navegar("/", { replace: true });
  }

  return (
    <section className="card">
      <h3>Sessão</h3>
      <p className="dica" style={{ marginTop: 0 }}>
        Esqueceu a conta aberta em outro aparelho? “Sair de todos” encerra todas as sessões na hora.
      </p>
      <div className="acoes-linha">
        <button className="btn-sec perigo" type="button" onClick={() => { sair(); navegar("/", { replace: true }); }}>
          Sair da conta
        </button>
        <button className="btn-sec" type="button" disabled={enviando} onClick={encerrarTodas}>
          Sair de todos os aparelhos
        </button>
      </div>
      <Mensagens erro={erro} />
    </section>
  );
}

// ---------------------------------------------------------------- verificação em duas etapas

/** Agrupa a chave de 4 em 4 letras para digitar no aplicativo sem se perder. */
const chaveLegivel = (segredo) => segredo.match(/.{1,4}/g).join(" ");

// O pacote só é baixado quando alguém configura o 2FA (fica fora do bundle principal).
function QrCode({ texto }) {
  const [imagem, setImagem] = useState(null);
  useEffect(() => {
    let ativo = true;
    import("qrcode")
      .then((qr) => qr.toDataURL(texto, { margin: 1, width: 200 }))
      .then((url) => { if (ativo) setImagem(url); })
      .catch(() => {}); // sem QR, a chave escrita logo abaixo continua servindo
    return () => { ativo = false; };
  }, [texto]);
  return imagem && <img className="qr-2fa" src={imagem} alt="QR code para o aplicativo autenticador" />;
}

function DoisFatores({ p, onMudou }) {
  const [config, setConfig] = useState(null); // { segredo, uri } durante a configuração
  const [codigo, setCodigo] = useState("");
  const [senha, setSenha] = useState("");
  const { erro, ok, setOk, enviando, executar } = useEnvio();
  const soDigitos = (e) => setCodigo(e.target.value.replace(/\D/g, "").slice(0, 6));

  async function iniciar() {
    const r = await executar(() => api.post("/perfil/dois-fatores/iniciar"));
    if (r) { setConfig(r.data); setCodigo(""); }
  }

  async function ativar(e) {
    e.preventDefault();
    const r = await executar(() => api.post("/perfil/dois-fatores/ativar", { codigo }));
    if (r) { setConfig(null); setCodigo(""); onMudou(true); setOk(r.data.mensagem); }
  }

  async function desativar(e) {
    e.preventDefault();
    const r = await executar(() => api.post("/perfil/dois-fatores/desativar", { senha_atual: senha, codigo }));
    if (r) { setSenha(""); setCodigo(""); onMudou(false); setOk(r.data.mensagem); }
  }

  const campoCodigo = (
    <label>Código do aplicativo
      <input value={codigo} onChange={soDigitos} inputMode="numeric" autoComplete="one-time-code"
        placeholder="000000" pattern="\d{6}" required />
    </label>
  );

  return (
    <section className="card">
      <h3>Verificação em duas etapas {p.dois_fatores && <span className="chip ativo">Ligada</span>}</h3>
      {!p.dois_fatores && !config && (
        <>
          <p className="dica" style={{ marginTop: 0 }}>
            Além da senha, o login pede um código do aplicativo autenticador do celular (Google Authenticator,
            Microsoft Authenticator, Authy...). {p.perfil === "administrador" && <b>Recomendado para administradores.</b>}
          </p>
          <button className="btn-sec" type="button" disabled={enviando} onClick={iniciar}>Configurar</button>
        </>
      )}
      {config && (
        <form className="form-col" onSubmit={ativar}>
          <p className="dica" style={{ marginTop: 0 }}>
            1. No aplicativo, adicione uma conta e leia o QR code:
          </p>
          <QrCode texto={config.uri} />
          <p className="dica">Sem câmera? Escolha digitar a chave ou, no celular, <a href={config.uri}>abra direto no
            aplicativo</a>:</p>
          <code className="chave-2fa">{chaveLegivel(config.segredo)}</code>
          <p className="dica">2. Digite o código de 6 dígitos que aparecer para ligar.</p>
          {campoCodigo}
          <div className="acoes-linha">
            <button className="btn" type="submit" disabled={enviando || codigo.length !== 6}>Ligar</button>
            <button className="btn-sec" type="button" onClick={() => setConfig(null)}>Cancelar</button>
          </div>
        </form>
      )}
      {p.dois_fatores && (
        <form className="form-col" onSubmit={desativar}>
          <p className="dica" style={{ marginTop: 0 }}>Para desligar, confirme a senha e um código do aplicativo.</p>
          <label>Senha atual
            <input type="password" value={senha} onChange={(e) => setSenha(e.target.value)}
              autoComplete="current-password" required />
          </label>
          {campoCodigo}
          <button className="btn-sec perigo" type="submit" disabled={enviando || codigo.length !== 6}>Desligar</button>
        </form>
      )}
      <Mensagens erro={erro} ok={ok} />
    </section>
  );
}
