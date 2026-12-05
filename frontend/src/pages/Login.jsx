import { useState } from "react";
import { mensagemErro } from "../api";
import { useAuth } from "../auth.jsx";
import Abas from "../components/Abas.jsx";
import Logo from "../components/Logo.jsx";

const TEXTOS = {
  aluno: { sub: "Acesse sua conta de aluno", cta: "Não tem conta?", link: "Criar conta" },
  equipe: { sub: "Acesse o painel da sua academia", cta: "Novo na equipe?", link: "Solicitar acesso" },
};

export default function Login({ aba, onAba, onCadastro, onEsqueci, onPrimeiroAcesso }) {
  const { entrar, aviso } = useAuth();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [manterConectado, setManterConectado] = useState(true);
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [desafio, setDesafio] = useState(null); // senha certa de quem usa verificação em duas etapas
  const t = TEXTOS[aba] || TEXTOS.equipe;

  function trocar(nova) {
    setErro("");
    onAba(nova);
  }

  if (desafio) {
    return (
      <section className="login">
        <CodigoDoisFatores desafio={desafio} manterConectado={manterConectado}
          onVoltar={() => { setDesafio(null); setSenha(""); }} />
      </section>
    );
  }

  async function enviar(e) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      // aba "aluno"/"equipe": o back-end confere o perfil
      const r = await entrar(email.trim(), senha, aba, manterConectado);
      if (r?.desafio) setDesafio(r.desafio);
    } catch (err) {
      setErro(mensagemErro(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section className="login">
      <div className="login-hero">
        <Logo variant="horizontal" />
        <div className="tagline">
          <span className="eyebrow">Gestão de academia</span>
          <h1>Treine a sua academia para <b>crescer.</b></h1>
          <p>Alunos, planos, aulas, check-ins e financeiro em um só lugar. Menos planilha, mais resultado.</p>
        </div>
      </div>

      <form className="login-form" onSubmit={enviar}>
        <div className="form-logo"><Logo variant="compacta" /></div>
        <h2>Entrar</h2>
        <p className="sub">{t.sub}</p>
        <Abas aba={aba} onAba={trocar} />

        <label>E-mail
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)}
            placeholder="voce@unifit.com.br" autoComplete="username" required />
        </label>

        <label>
          <span className="label-row">
            <span>Senha</span>
            <button type="button" className="linkbtn" onClick={onEsqueci}>Esqueci a senha</button>
          </span>
          <input type="password" value={senha} onChange={(e) => setSenha(e.target.value)}
            placeholder="••••••••" autoComplete="current-password" required />
        </label>

        <label className="check" title="Desmarque em computador compartilhado: a sessão termina ao fechar o navegador.">
          <input type="checkbox" checked={manterConectado} onChange={(e) => setManterConectado(e.target.checked)} />
          Manter conectado
        </label>

        <div className="err" role="alert">{erro || aviso}</div>

        <button className="btn" type="submit" disabled={enviando}>
          {enviando ? "Entrando..." : "Entrar no painel"}
        </button>

        <p className="rodape">
          {t.cta} <button type="button" className="linkbtn" onClick={onCadastro}>{t.link}</button>
        </p>
        {aba === "aluno" && (
          <p className="rodape primeiro-acesso">
            Matriculado pela recepção? <button type="button" className="linkbtn" onClick={onPrimeiroAcesso}>Primeiro acesso</button>
          </p>
        )}
      </form>
    </section>
  );
}

/** Segunda etapa do login: o código de 6 dígitos do aplicativo autenticador (vale 5 minutos após a senha). */
function CodigoDoisFatores({ desafio, manterConectado, onVoltar }) {
  const { entrarComCodigo } = useAuth();
  const [codigo, setCodigo] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function enviar(e) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      await entrarComCodigo(desafio, codigo, manterConectado);
    } catch (err) {
      setErro(mensagemErro(err));
      setEnviando(false);
    }
  }

  return (
    <form className="login-form" onSubmit={enviar}>
      <div className="form-logo"><Logo variant="compacta" /></div>
      <h2>Verificação em duas etapas</h2>
      <p className="sub">Abra o aplicativo autenticador no celular e digite o código de 6 dígitos da UniFit.</p>
      <label>Código
        <input value={codigo} onChange={(e) => setCodigo(e.target.value.replace(/\D/g, "").slice(0, 6))}
          inputMode="numeric" autoComplete="one-time-code" placeholder="000000" pattern="\d{6}" required autoFocus />
      </label>
      <div className="err" role="alert">{erro}</div>
      <button className="btn" type="submit" disabled={enviando || codigo.length !== 6}>
        {enviando ? "Conferindo..." : "Entrar"}
      </button>
      <p className="rodape">
        Perdeu o celular? Peça ao administrador para desligar a verificação da sua conta.{" "}
        <button type="button" className="linkbtn" onClick={onVoltar}>Voltar</button>
      </p>
    </form>
  );
}
