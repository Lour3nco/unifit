// Contas da grade de aulas (tela Aulas & Agenda), separadas do componente para poderem ser testadas.

// Mesma numeração do backend (aulas.dia_semana): 0 = segunda ... 6 = domingo.
export const DIAS_DA_SEMANA = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];

export const GRADE_INICIO_MIN = 6 * 60; // a grade vai das 06:00...
export const GRADE_FIM_MIN = 22 * 60;   // ...às 22:00
// 1,4 px por minuto: uma aula de 1 hora tem 84 px, o bastante para horário, nome, instrutor e lotação
export const PX_POR_MINUTO = 1.4;
export const GRADE_ALTURA_PX = (GRADE_FIM_MIN - GRADE_INICIO_MIN) * PX_POR_MINUTO;
const ALTURA_MINIMA_PX = 42;          // 30 minutos
const ALTURA_CARTAO_COMPLETO_PX = 80; // abaixo disso o cartão mostra só horário, lotação e nome

const paraMinutos = (hhmm) => { const [h, m] = hhmm.split(":").map(Number); return h * 60 + m; };
const comoData = (iso) => new Date(`${iso}T00:00:00`);

export function somarDias(iso, dias) {
  const d = comoData(iso);
  d.setDate(d.getDate() + dias);
  return d.toLocaleDateString("sv-SE"); // AAAA-MM-DD
}

const diaDoMes = (iso) => comoData(iso).getDate();
const mesAbreviado = (iso) => comoData(iso).toLocaleDateString("pt-BR", { month: "short" }).replace(".", "");

/** "Semana 2–8 dez" ou, quando a semana atravessa o mês, "Semana 30 nov – 6 dez". */
export function rotuloSemana(segundaISO) {
  const domingoISO = somarDias(segundaISO, 6);
  const [mesInicio, mesFim] = [mesAbreviado(segundaISO), mesAbreviado(domingoISO)];
  return mesInicio === mesFim
    ? `Semana ${diaDoMes(segundaISO)}–${diaDoMes(domingoISO)} ${mesFim}`
    : `Semana ${diaDoMes(segundaISO)} ${mesInicio} – ${diaDoMes(domingoISO)} ${mesFim}`;
}

/** Posição do cartão da aula na coluna do dia, em px, e se ele precisa da versão compacta. */
export function posicaoNaGrade({ hora_inicio, hora_fim }) {
  const inicio = paraMinutos(hora_inicio);
  const altura = Math.max((paraMinutos(hora_fim) - inicio) * PX_POR_MINUTO, ALTURA_MINIMA_PX);
  return {
    top: (inicio - GRADE_INICIO_MIN) * PX_POR_MINUTO,
    height: altura,
    compacto: altura < ALTURA_CARTAO_COMPLETO_PX,
  };
}

/** Topo, em px, da marca de cada hora cheia exibida ao lado da grade. */
export const topoDaHora = (hora) => (hora * 60 - GRADE_INICIO_MIN) * PX_POR_MINUTO;

/**
 * Dados do formulário "Editar aula" a partir de uma aula da grade (que traz aula_id) ou da lista (que traz id).
 * Devolve id null para "Nova aula".
 */
export function formularioDaAula(aula) {
  return {
    id: aula?.aula_id ?? aula?.id ?? null,
    valores: {
      nome: aula?.nome || "",
      instrutor_id: aula?.instrutor_id ? String(aula.instrutor_id) : "",
      dia_semana: aula?.dia_semana ?? 0,
      hora_inicio: aula?.hora_inicio || "06:30",
      hora_fim: aula?.hora_fim || "07:30",
      capacidade: aula?.capacidade || 20,
    },
  };
}
