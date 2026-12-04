/**
 * Navegação entre as páginas de uma lista paginada no servidor ({ itens, total, pagina, por_pagina }).
 * Mostra a primeira, a última e as vizinhas da atual, com "…" nos saltos.
 */
export default function Paginacao({ pagina, porPagina, total, rotulo = "registros", onMudar }) {
  if (!total) return null;
  const totalPaginas = Math.max(1, Math.ceil(total / porPagina));
  const numeros = Array.from({ length: totalPaginas }, (_, i) => i + 1)
    .filter((n) => n === 1 || n === totalPaginas || Math.abs(n - pagina) <= 1);

  return (
    <div className="toolbar" style={{ justifyContent: "space-between", marginTop: 16 }}>
      <span className="hint">
        Mostrando {(pagina - 1) * porPagina + 1}–{Math.min(pagina * porPagina, total)} de {total} {rotulo}
      </span>
      {totalPaginas > 1 && (
        <nav className="paginacao" aria-label="Páginas">
          <button type="button" onClick={() => onMudar(pagina - 1)} disabled={pagina === 1} aria-label="Página anterior">‹</button>
          {numeros.map((n, i) => (
            <span key={n} style={{ display: "contents" }}>
              {i > 0 && n - numeros[i - 1] > 1 && <button type="button" disabled>…</button>}
              <button type="button" aria-current={n === pagina ? "page" : undefined} onClick={() => onMudar(n)}>{n}</button>
            </span>
          ))}
          <button type="button" onClick={() => onMudar(pagina + 1)} disabled={pagina === totalPaginas} aria-label="Próxima página">›</button>
        </nav>
      )}
    </div>
  );
}
