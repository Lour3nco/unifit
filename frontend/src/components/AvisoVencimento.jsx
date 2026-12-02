import { useNavigate } from "react-router-dom";
import { hojeISO } from "../formato";

const moeda = (v) => Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

/** Mensalidade em aberto que vence hoje e que o aluno ainda não informou ter pago (ou null). */
export function venceHoje(pagamentos) {
  const hoje = hojeISO();
  return (pagamentos || []).find((p) =>
    p.status === "pendente" && !p.informado_em && String(p.vencimento).slice(0, 10) === hoje) || null;
}

/**
 * Aviso para o aluno: a mensalidade vence hoje. A partir de amanhã ela fica em atraso e o app bloqueia o
 * check-in e as aulas. Some sozinho quando o aluno informa o pagamento.
 * comLink: mostra o botão que leva à tela de Pagamentos (usado fora dela).
 */
export default function AvisoVencimento({ pagamentos, comLink = false }) {
  const navegar = useNavigate();
  const p = venceHoje(pagamentos);
  if (!p) return null;
  return (
    <div className="aviso aviso-vencimento" role="alert">
      <div>
        <strong>Sua mensalidade vence hoje.</strong>{" "}
        Pague {moeda(p.valor)} e clique em “Informar pagamento” para não perder o acesso ao check-in e às aulas
        a partir de amanhã.
      </div>
      {comLink && (
        <button className="btn-sec" type="button" onClick={() => navegar("/pagamentos")}>Ir para Pagamentos</button>
      )}
    </div>
  );
}
