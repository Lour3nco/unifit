import { describe, expect, it } from "vitest";
import { menuDoAluno, precisaEscolherPrimeiroPlano, situacaoDoAluno, telaInicial } from "./acessoAluno";

const HOJE = "2026-12-01";
const ITENS = [{ rota: "/inicio" }, { rota: "/pagamentos" }, { rota: "/aulas" }, { rota: "/check-in" }];
const matricula = (status, fim) => ({ status, fim, plano: "Mensal" });
const pagamento = (status, informado_em = null) => ({ status, informado_em });

describe("situacaoDoAluno", () => {
  it("recém-cadastrado, sem plano", () => {
    expect(situacaoDoAluno({ matricula: null, pagamentos: [] }, HOJE))
      .toEqual({ planoAtivo: false, jaTeveMatricula: false, devePrimeiroPagamento: false });
  });

  it("acabou de escolher o plano: deve a primeira mensalidade", () => {
    const s = situacaoDoAluno({ matricula: matricula("ativa", "2026-12-31"), pagamentos: [pagamento("pendente")] }, HOJE);
    expect(s).toEqual({ planoAtivo: true, jaTeveMatricula: true, devePrimeiroPagamento: true });
  });

  it("já informou o primeiro pagamento: não é mais levado a Pagamentos", () => {
    const s = situacaoDoAluno({ matricula: matricula("ativa", "2026-12-31"),
      pagamentos: [pagamento("pendente", "2026-12-01T10:00:00Z")] }, HOJE);
    expect(s.devePrimeiroPagamento).toBe(false);
  });

  it("renovação pendente de quem já pagou antes não conta como primeira mensalidade", () => {
    const s = situacaoDoAluno({ matricula: matricula("ativa", "2026-12-31"),
      pagamentos: [pagamento("pendente"), pagamento("pago")] }, HOJE);
    expect(s.devePrimeiroPagamento).toBe(false);
  });

  it.each([["vencido", matricula("ativa", "2026-11-30")], ["trancado", matricula("trancada", "2026-12-31")],
    ["cancelado", matricula("cancelada", "2026-12-31")]])("plano %s não está ativo, mas já existiu", (_, m) => {
    expect(situacaoDoAluno({ matricula: m, pagamentos: [] }, HOJE)).toMatchObject({ planoAtivo: false, jaTeveMatricula: true });
  });
});

describe("navegação do aluno", () => {
  const vencido = situacaoDoAluno({ matricula: matricula("ativa", "2026-11-01"), pagamentos: [] }, HOJE);
  const novo = situacaoDoAluno({ matricula: null, pagamentos: [] }, HOJE);
  const emDia = situacaoDoAluno({ matricula: matricula("ativa", "2026-12-31"), pagamentos: [pagamento("pago")] }, HOJE);

  it("plano vencido ou trancado alcança Pagamentos pelo menu (antes ia para a escolha de plano)", () => {
    expect(menuDoAluno(ITENS, vencido).map((i) => i.rota)).toEqual(["/pagamentos"]);
    expect(precisaEscolherPrimeiroPlano(vencido, "/inicio")).toBe(false);
    expect(telaInicial(menuDoAluno(ITENS, vencido), vencido)).toBe("/pagamentos");
  });

  it("quem nunca teve plano vê a escolha de plano, mas pode abrir Pagamentos e Meu perfil", () => {
    expect(precisaEscolherPrimeiroPlano(novo, "/inicio")).toBe(true);
    expect(precisaEscolherPrimeiroPlano(novo, "/pagamentos")).toBe(false);
    expect(precisaEscolherPrimeiroPlano(novo, "/perfil")).toBe(false);
  });

  it("com plano em dia, o menu é completo e a entrada é a primeira tela", () => {
    expect(menuDoAluno(ITENS, emDia)).toEqual(ITENS);
    expect(telaInicial(ITENS, emDia)).toBe("/inicio");
  });

  it("depois de escolher o plano, a entrada é Pagamentos (antes caía em Meus dados)", () => {
    const recem = situacaoDoAluno({ matricula: matricula("ativa", "2026-12-31"), pagamentos: [pagamento("pendente")] }, HOJE);
    expect(telaInicial(menuDoAluno(ITENS, recem), recem)).toBe("/pagamentos");
  });
});
