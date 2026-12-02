// O que o aluno alcança na interface conforme a situação do plano, e para qual tela ele vai ao entrar.
// A API continua sendo quem bloqueia de verdade (regra única exige_acesso); aqui só se decide a navegação.

// Telas liberadas mesmo sem plano ativo: pagar/regularizar e cuidar da própria conta.
export const ROTAS_SEM_PLANO = ["/pagamentos", "/perfil"];

// Equipe, ou aluno cujo resumo não carregou: a navegação não restringe (a API restringe).
export const SEM_RESTRICAO = { planoAtivo: true, jaTeveMatricula: true, devePrimeiroPagamento: false };

/** Resume o /meu/resumo do aluno no que importa para a navegação. hojeISO: "AAAA-MM-DD". */
export function situacaoDoAluno(resumo, hojeISO) {
  const m = resumo?.matricula;
  const pagamentos = resumo?.pagamentos || [];
  return {
    planoAtivo: Boolean(m && m.status === "ativa" && (!m.fim || String(m.fim).slice(0, 10) >= hojeISO)),
    jaTeveMatricula: Boolean(m),
    // recém-contratado: nunca pagou nada e a primeira mensalidade está em aberto, ainda sem o aviso de pagamento
    devePrimeiroPagamento: pagamentos.length > 0 && !pagamentos.some((p) => p.status === "pago")
      && pagamentos.some((p) => p.status === "pendente" && !p.informado_em),
  };
}

/** Primeiro acesso sem nenhum plano: mostra a tela de boas-vindas com a escolha do plano. */
export const precisaEscolherPrimeiroPlano = (situacao, rota) =>
  !situacao.planoAtivo && !situacao.jaTeveMatricula && !ROTAS_SEM_PLANO.includes(rota);

/** Itens do menu do aluno: com plano vencido, trancado ou cancelado, só o que serve para regularizar. */
export const menuDoAluno = (itens, situacao) =>
  (situacao.planoAtivo ? itens : itens.filter((item) => ROTAS_SEM_PLANO.includes(item.rota)));

/** Tela de entrada: quem ainda deve a primeira mensalidade vai direto para Pagamentos. */
export function telaInicial(itens, situacao) {
  const pagamentos = itens.find((item) => item.rota === "/pagamentos");
  return (situacao.devePrimeiroPagamento && pagamentos ? pagamentos : itens[0]).rota;
}
