import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import api, { mensagemErro } from "../api";
import { useAuth } from "../auth.jsx";
import Logo from "../components/Logo.jsx";
import { telefoneMascara } from "../formato";

function Hero() {
  return (
    <div className="login-hero">
      <Logo variant="horizontal" />
      <div className="tagline">
        <span className="eyebrow">Gestão de academia</span>
        <h1>Treine a sua academia para <b>crescer.</b></h1>
        <p>Alunos, planos, aulas, check-ins e financeiro em um só lugar. Menos planilha, mais resultado.</p>
      </div>
    </div>
  );
}


/** Pede o link de troca de senha por e-mail ou SMS. */
export default function EsqueciSenha({ onVoltar }) {
  const [canal, setCanal] = useState("email");
  const [valor, setValor] = useState("");
  const [erro, setErro] = useState("");
  const [ok, setOk] = useState("");
  const [enviando, setEnviando] = useState(false);

  function trocar(novo) {
    setCanal(novo); setValor(""); setErro(""); setOk("");
  }

  async function enviar(e) {
    e.preventDefault();
    setErro(""); setOk("");
    setEnviando(true);
    try {
      const corpo = canal === "email" ? { email: valor.trim() } : { telefone: valor };
      const { data } = await api.post("/auth/esqueci-senha", corpo);
      setOk(data.mensagem);
    } catch (err) {
      setErro(mensagemErro(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section className="login">
      <Hero />
      <form className="login-form" onSubmit={enviar}>
        <div className="form-logo"><Logo variant="compacta" /></div>
        <h2>Esqueci a senha</h2>
        <p className="sub">Enviamos um link para você criar uma nova senha.</p>

        <div className="abas" role="tablist" aria-label="Receber o link por">
          <button type="button" role="tab" aria-selected={canal === "email"} onClick={() => trocar("email")}>E-mail</button>
          <button type="button" role="tab" aria-selected={canal === "sms"} onClick={() => trocar("sms")}>Telefone (SMS)</button>
        </div>

        {canal === "email" ? (
          <label>E-mail da conta
            <input type="email" value={valor} onChange={(e) => setValor(e.target.value)}
              placeholder="voce@unifit.com.br" autoComplete="username" required />
          </label>
        ) : (
          <label>Celular cadastrado
            <input type="tel" value={valor} onChange={(e) => setValor(telefoneMascara(e.target.value))}
              placeholder="(11) 98888-7777" autoComplete="tel" required />
            <small className="hint">O telefone precisa estar no seu cadastro de aluno. Equipe: use o e-mail.</small>
          </label>
        )}

        <div className="err" role="alert">{erro}</div>
        {ok && <div className="okmsg" role="status">{ok}</div>}

        <button className="btn" type="submit" disabled={enviando}>
          {enviando ? "Enviando..." : canal === "email" ? "Enviar link por e-mail" : "Enviar link por SMS"}
        </button>
        <p className="rodape"><button type="button" className="linkbtn" onClick={onVoltar}>Voltar para o login</button></p>
      </form>
    </section>
  );
}

/** Aberta pelo link do e-mail/SMS: /redefinir-senha?token=... */
export function RedefinirSenha({ onVoltar }) {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [senha, setSenha] = useState("");
  const [confirmar, setConfirmar] = useState("");
  const [erro, setErro] = useState("");
  const [ok, setOk] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function enviar(e) {
    e.preventDefault();
    setErro("");
    if (senha.length < 8) return setErro("A senha precisa ter pelo menos 8 caracteres.");
    if (senha !== confirmar) return setErro("As senhas não conferem.");
    setEnviando(true);
    try {
      const { data } = await api.post("/auth/redefinir-senha", { token, senha });
      setOk(data.mensagem);
    } catch (err) {
      setErro(mensagemErro(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section className="login">
      <Hero />
      <form className="login-form" onSubmit={enviar}>
        <div className="form-logo"><Logo variant="compacta" /></div>
        <h2>Nova senha</h2>
        {!token ? (
          <div className="err" role="alert">Link incompleto. Abra o link exatamente como recebeu ou peça um novo.</div>
        ) : ok ? (
          <div className="okmsg" role="status">{ok}</div>
        ) : (
          <>
            <p className="sub">Escolha uma senha com pelo menos 8 caracteres.</p>
            <label>Nova senha
              <input type="password" value={senha} onChange={(e) => setSenha(e.target.value)}
                autoComplete="new-password" minLength={8} maxLength={72} required />
            </label>
            <label>Repita a nova senha
              <input type="password" value={confirmar} onChange={(e) => setConfirmar(e.target.value)}
                autoComplete="new-password" required />
            </label>
            <div className="err" role="alert">{erro}</div>
            <button className="btn" type="submit" disabled={enviando}>{enviando ? "Salvando..." : "Salvar nova senha"}</button>
          </>
        )}
        <p className="rodape"><button type="button" className="linkbtn" onClick={onVoltar}>Ir para o login</button></p>
      </form>
    </section>
  );
}

/** Link enviado ao NOVO e-mail pela tela "Meu perfil". Confirma só no clique do botão: alguns provedores de
 * e-mail abrem os links sozinhos (para checar vírus) e isso não pode trocar o e-mail de ninguém. */
export function ConfirmarEmail({ onVoltar }) {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [erro, setErro] = useState("");
  const [ok, setOk] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function confirmar(e) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      const { data } = await api.post("/auth/confirmar-email", { token });
      setOk(data.mensagem);
    } catch (err) {
      setErro(mensagemErro(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section className="login">
      <Hero />
      <form className="login-form" onSubmit={confirmar}>
        <div className="form-logo"><Logo variant="compacta" /></div>
        <h2>Confirmar e-mail</h2>
        {!token ? (
          <div className="err" role="alert">Link incompleto. Abra o link exatamente como recebeu ou peça a troca de novo.</div>
        ) : ok ? (
          <div className="okmsg" role="status">{ok}</div>
        ) : (
          <>
            <p className="sub">Clique no botão para usar este endereço como seu novo e-mail de acesso ao UniFit.</p>
            <div className="err" role="alert">{erro}</div>
            <button className="btn" type="submit" disabled={enviando}>{enviando ? "Confirmando..." : "Confirmar novo e-mail"}</button>
          </>
        )}
        <button type="button" className="linkbtn" onClick={onVoltar} style={{ marginTop: 14 }}>Ir para o login</button>
      </form>
    </section>
  );
}

/** Aluno cadastrado pela recepção: informa o e-mail da ficha e recebe o link para criar a senha. */
export function PrimeiroAcesso({ onVoltar }) {
  const [email, setEmail] = useState("");
  const [erro, setErro] = useState("");
  const [ok, setOk] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function enviar(e) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      const { data } = await api.post("/auth/primeiro-acesso", { email: email.trim() });
      setOk(data.mensagem);
    } catch (err) {
      setErro(mensagemErro(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section className="login">
      <Hero />
      <form className="login-form" onSubmit={enviar}>
        <div className="form-logo"><Logo variant="compacta" /></div>
        <h2>Primeiro acesso</h2>
        {ok ? (
          <div className="okmsg" role="status">{ok}</div>
        ) : (
          <>
            <p className="sub">Foi matriculado pela recepção? Informe o e-mail que você deu no cadastro e enviaremos um
              link para você criar sua senha.</p>
            <label>E-mail
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email"
                placeholder="voce@email.com" required />
            </label>
            <div className="err" role="alert">{erro}</div>
            <button className="btn" type="submit" disabled={enviando}>{enviando ? "Enviando..." : "Enviar link"}</button>
            <p className="sub" style={{ marginTop: 12 }}>Não tem e-mail no cadastro? Peça para a recepção incluir.</p>
          </>
        )}
        <button type="button" className="linkbtn" onClick={onVoltar} style={{ marginTop: 14 }}>Voltar para o login</button>
      </form>
    </section>
  );
}

/** Link do primeiro acesso: cria a senha, a conta nasce ligada à ficha e o aluno já entra. */
export function CriarSenha({ onVoltar, onPronto }) {
  const { entrarComToken } = useAuth();
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [senha, setSenha] = useState("");
  const [confirmar, setConfirmar] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function enviar(e) {
    e.preventDefault();
    setErro("");
    if (senha.length < 8) return setErro("A senha precisa ter pelo menos 8 caracteres.");
    if (senha !== confirmar) return setErro("As senhas não conferem.");
    setEnviando(true);
    try {
      const { data } = await api.post("/auth/criar-senha", { token, senha });
      entrarComToken(data);
      onPronto();
    } catch (err) {
      setErro(mensagemErro(err));
      setEnviando(false);
    }
  }

  return (
    <section className="login">
      <Hero />
      <form className="login-form" onSubmit={enviar}>
        <div className="form-logo"><Logo variant="compacta" /></div>
        <h2>Crie sua senha</h2>
        {!token ? (
          <div className="err" role="alert">Link incompleto. Abra o link exatamente como recebeu ou peça um novo em “Primeiro acesso”.</div>
        ) : (
          <>
            <p className="sub">Bem-vindo ao UniFit! Escolha uma senha com pelo menos 8 caracteres para entrar no app.</p>
            <label>Senha
              <input type="password" value={senha} onChange={(e) => setSenha(e.target.value)}
                autoComplete="new-password" minLength={8} maxLength={72} required />
            </label>
            <label>Repita a senha
              <input type="password" value={confirmar} onChange={(e) => setConfirmar(e.target.value)}
                autoComplete="new-password" required />
            </label>
            <div className="err" role="alert">{erro}</div>
            <button className="btn" type="submit" disabled={enviando}>{enviando ? "Criando..." : "Criar senha e entrar"}</button>
          </>
        )}
        <button type="button" className="linkbtn" onClick={onVoltar} style={{ marginTop: 14 }}>Ir para o login</button>
      </form>
    </section>
  );
}
