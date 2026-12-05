// Regras do tema conferidas direto nos arquivos (B14 e B15 da Sprint 08 eram erros de CSS que nenhum teste via).
import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const PASTA = dirname(fileURLToPath(import.meta.url));
const CSS = readFileSync(join(PASTA, "styles.css"), "utf-8");

function arquivos(pasta) {
  return readdirSync(pasta).flatMap((nome) => {
    const caminho = join(pasta, nome);
    if (statSync(caminho).isDirectory()) return arquivos(caminho);
    return /\.(jsx|js)$/.test(nome) && !/\.test\./.test(nome) ? [caminho] : [];
  });
}

const definidas = new Set([...CSS.matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]));

describe("tema (styles.css)", () => {
  it("toda variável var(--...) usada nas telas existe no tema (B14: linhas do gráfico de postura sumiam)", () => {
    const usadas = arquivos(PASTA).flatMap((arquivo) => [...readFileSync(arquivo, "utf-8").matchAll(/var\((--[\w-]+)\)/g)]
      .map((m) => `${m[1]} em ${arquivo.slice(PASTA.length + 1)}`));
    const faltando = usadas.filter((uso) => !definidas.has(uso.split(" ")[0]));
    expect(faltando).toEqual([]);
  });

  it("as cores das séries dos gráficos estão definidas", () => {
    for (const serie of ["--s1", "--s2", "--s3", "--s4"]) expect(definidas.has(serie)).toBe(true);
  });

  it("o estilo de coluna do menu não vale para outros <nav>, como a paginação (B15)", () => {
    expect(CSS).not.toMatch(/(^|[}\n])\s*nav\{/); // "nav{" solto, no começo do seletor
    expect(CSS).toMatch(/aside nav\{[^}]*flex-direction:column/);
  });
});
