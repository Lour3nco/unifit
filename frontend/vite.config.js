import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { readFileSync } from "node:fs";

const { version } = JSON.parse(readFileSync(new URL("./package.json", import.meta.url), "utf-8"));

// host: true faz o Vite escutar em toda a rede (0.0.0.0), para acessar de outro aparelho pelo IP do PC.
// /api é repassado ao backend: o navegador fala só com o Vite (mesma origem), então funciona igual pelo
// IP da rede ou por localhost, sem depender do IP do PC no frontend/.env.
// S5: os mesmos cabeçalhos do nginx de produção (sem a CSP: o modo dev do React usa script inline).
const CABECALHOS = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer",
};

export default defineConfig({
  plugins: [react()],
  define: { __VERSAO__: JSON.stringify(version) }, // aparece no rodapé do menu
  preview: { headers: CABECALHOS },
  server: {
    headers: CABECALHOS,
    host: true,
    port: 5173,
    // libera qualquer hostname (necessário para acesso via túnel cloudflared/ngrok, que usam domínios aleatórios).
    // O app tem login próprio; ainda assim só compartilhe a URL do túnel com quem deve acessar.
    allowedHosts: true,
    proxy: {
      "/api": {
        target: process.env.API_PROXY_TARGET || "http://localhost:8000",
        rewrite: (caminho) => caminho.replace(/^\/api/, ""),
        xfwd: true, // repassa o IP real do aluno (o limite de login por IP depende disso)
        // avisa o backend que, por aqui, a API fica em /api (Swagger e openapi.json usam isso; ex.: SoapUI)
        headers: { "X-Forwarded-Prefix": "/api" },
      },
    },
  },
});
