import { useEffect, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { SEM_RESTRICAO, menuDoAluno, precisaEscolherPrimeiroPlano, situacaoDoAluno, telaInicial } from "./acessoAluno";
import api from "./api";
import { useAuth } from "./auth.jsx";
import Login from "./pages/Login.jsx";
import Cadastro from "./pages/Cadastro.jsx";
import EscolherPlano from "./pages/EscolherPlano.jsx";
import EsqueciSenha, { ConfirmarEmail, CriarSenha, PrimeiroAcesso, RedefinirSenha } from "./pages/EsqueciSenha.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Inicio from "./pages/Inicio.jsx";
import Perfil from "./pages/Perfil.jsx";
import MeusTreinos from "./pages/MeusTreinos.jsx";
import MeuCheckin from "./pages/MeuCheckin.jsx";
import MeusPagamentos from "./pages/MeusPagamentos.jsx";
import Alunos from "./pages/Alunos.jsx";
import PlanosMatriculas from "./pages/PlanosMatriculas.jsx";
import Financeiro from "./pages/Financeiro.jsx";
import CheckinRecepcao from "./pages/CheckinRecepcao.jsx";
import Treinos from "./pages/Treinos.jsx";
import Postura from "./pages/Postura.jsx";
import Relatorios from "./pages/Relatorios.jsx";
import Usuarios from "./pages/Usuarios.jsx";
import Aulas from "./pages/Aulas.jsx";
import Auditoria from "./pages/Auditoria.jsx";
import Sidebar, { MENU } from "./components/Sidebar.jsx";
import PageHeader from "./components/PageHeader.jsx";
import Logo from "./components/Logo.jsx";
import { hojeISO } from "./formato";

// telas que montam o próprio cabeçalho (com ações à direita); as demais usam o cabeçalho padrão
const HEADER_PROPRIO = new Set(["/dashboard", "/aulas", "/alunos", "/planos"]);

const PERFIL = { nome: "Meu perfil", rota: "/perfil", eyebrow: "Minha conta" };

// situação do plano do aluno, que decide o menu e a tela de entrada (ver acessoAluno.js)
async function carregarSituacao(usuario) {
  if (usuario.perfil !== "aluno") return SEM_RESTRICAO;
  try {
    const { data } = await api.get("/meu/resumo");
    return situacaoDoAluno(data, hojeISO());
  } catch {
    return SEM_RESTRICAO; // sem o resumo não restringe a navegação: a API continua barrando o que não pode
  }
}

function abaSalva() {
  try {
    return localStorage.getItem("gymai_aba") === "equipe" ? "equipe" : "aluno";
  } catch {
    return "aluno";
  }
}

export default function App() {
  const { usuario, carregando, semConexao, verificar } = useAuth();
  const { pathname, state } = useLocation();
  const navegar = useNavigate();
  const [aba, setAba] = useState(abaSalva); // lembra a última aba usada neste navegador
  const [menuAberto, setMenuAberto] = useState(false);
  const [situacao, setSituacao] = useState(null); // null = verificando
  const recarregarSituacao = () => carregarSituacao(usuario).then(setSituacao);

  useEffect(() => {
    setSituacao(null);
    if (usuario) recarregarSituacao();
  }, [usuario?.id, usuario?.perfil]); // trocar nome/foto no perfil não refaz a checagem do plano

  if (carregando) return null;
  // o link do e-mail/SMS abre esta tela mesmo com alguém logado neste navegador
  if (pathname === "/redefinir-senha") return <RedefinirSenha onVoltar={() => navegar("/", { replace: true })} />;
  if (pathname === "/confirmar-email") return <ConfirmarEmail onVoltar={() => navegar("/", { replace: true })} />;
  // link do primeiro acesso: cria a conta e já entra (substitui quem estiver logado neste navegador)
  if (pathname === "/criar-senha") return <CriarSenha onVoltar={() => navegar("/", { replace: true })} onPronto={() => navegar("/", { replace: true })} />;
  if (semConexao) {
    return (
      <section className="erro-pagina" role="alert">
        <Logo />
        <strong className="codigo">503</strong>
        <h1>Serviço indisponível</h1>
        <p>Não conseguimos carregar esta página agora. Aguarde alguns instantes e tente novamente.</p>
        <button type="button" className="btn" onClick={verificar}>Tentar novamente</button>
      </section>
    );
  }
  if (!usuario) {
    const mudarAba = (nova) => {
      setAba(nova);
      try { localStorage.setItem("gymai_aba", nova); } catch { /* sem armazenamento: só não lembra */ }
    };
    // sem login, endereço de tela interna volta para "/" (guardando a tela em "voltar": quem abriu um
    // link ou teve a sessão expirada volta para ela depois de entrar)
    if (!["/", "/cadastro", "/esqueci-senha", "/primeiro-acesso"].includes(pathname)) return <Navigate to="/" replace state={{ voltar: pathname }} />;
    if (pathname === "/esqueci-senha") return <EsqueciSenha onVoltar={() => navegar("/")} />;
    if (pathname === "/primeiro-acesso") return <PrimeiroAcesso onVoltar={() => navegar("/")} />;
    return pathname === "/cadastro"
      ? <Cadastro aba={aba} onAba={mudarAba} onLogin={() => navegar("/")} />
      : <Login aba={aba} onAba={mudarAba} onCadastro={() => navegar("/cadastro")} onEsqueci={() => navegar("/esqueci-senha")}
          onPrimeiroAcesso={() => navegar("/primeiro-acesso")} />;
  }

  if (situacao === null) return null; // verificando o plano do aluno
  // 1º acesso sem nenhum plano (ex.: logo após o cadastro): escolhe o plano antes de entrar
  if (precisaEscolherPrimeiroPlano(situacao, pathname)) {
    return (
      <EscolherPlano onEscolhido={(mensagem) => {
        recarregarSituacao();
        navegar("/pagamentos", { replace: true, state: { mensagem } }); // leva para a primeira mensalidade
      }} />
    );
  }

  // endereço sem tela ou de uma tela que o perfil não acessa: vai para a tela guardada antes do login
  // (se o perfil puder vê-la) ou para a tela de entrada. Aluno com plano vencido/trancado só vê Pagamentos.
  const doPerfil = MENU.filter((m) => m.perfis.includes(usuario.perfil));
  const permitidas = usuario.perfil === "aluno" ? menuDoAluno(doPerfil, situacao) : doPerfil;
  if (pathname === "/meus-dados") return <Navigate to="/inicio" replace />; // endereço antigo
  // "Meu perfil" não está no menu: abre pelo card do usuário, no rodapé do menu (todos os perfis)
  const item = pathname === "/perfil" ? PERFIL : permitidas.find((m) => m.rota === pathname);
  if (!item) {
    const voltar = permitidas.find((m) => m.rota === state?.voltar);
    return <Navigate to={voltar ? voltar.rota : telaInicial(permitidas, situacao)} replace />;
  }
  const atual = item.nome;

  return (
    <div className="app">
      <Sidebar itens={permitidas} atual={atual} onSelecionar={(rota) => { navegar(rota); setMenuAberto(false); }} aberto={menuAberto} />
      {menuAberto && <div className="backdrop" onClick={() => setMenuAberto(false)} aria-hidden="true" />}
      <main>
        <button className="menu-btn" onClick={() => setMenuAberto(!menuAberto)}
          aria-expanded={menuAberto} aria-label="Abrir menu">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M3 6h18M3 12h18M3 18h18" /></svg>
          Menu
        </button>
        {!HEADER_PROPRIO.has(item.rota) && <PageHeader eyebrow={item.eyebrow} title={atual} />}
        {atual === "Dashboard" ? <Dashboard />
          : atual === "Usuários" ? <Usuarios />
          : atual === "Início" ? <Inicio />
          : atual === "Meu perfil" ? <Perfil />
          : atual === "Pagamentos" ? <MeusPagamentos onSituacaoMudou={recarregarSituacao} />
          : atual === "Check-in" ? (usuario.perfil === "aluno" ? <MeuCheckin /> : <CheckinRecepcao />)
          : atual === "Alunos" ? <Alunos />
          : atual === "Planos e matrículas" ? <PlanosMatriculas />
          : atual === "Aulas & Agenda" ? <Aulas />
          : atual === "Financeiro" ? <Financeiro />
          : atual === "Treinos" ? (usuario.perfil === "aluno" ? <MeusTreinos /> : <Treinos />)
          : atual === "Análise de postura" ? <Postura />
          : atual === "Relatórios" ? <Relatorios />
          : atual === "Auditoria" ? <Auditoria />
          : null}
      </main>
    </div>
  );
}