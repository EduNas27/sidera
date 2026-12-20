/* Sidera — página inicial do Firefox.
 *
 * Tudo o que se ajusta na página fica no localStorage (chaves "sidera-nova-aba:*").
 * O app Sidera grava dados/config.js (window.SIDERA_NOVA_ABA) com fundo, avatar, paleta e nome:
 * a paleta vem pronta porque, em file://, o Firefox não deixa o canvas ler pixels de outro arquivo.
 * Imagens escolhidas aqui na página viram data: URL (essas o canvas lê), e a paleta é feita aqui.
 */
"use strict";

const APP = window.SIDERA_NOVA_ABA || {};
const CHAVE = "sidera-nova-aba:";
const AZUL = "#7aa7ff", ROSA = "#ff7aa8";
const FUNDO_ESCURO = [11, 16, 32];                      // fundo de referência para o contraste

const ITENS = {
  saudacao: "Avatar, saudação e data", relogio: "Relógio", busca: "Busca", atalhos: "Atalhos",
  tarefas: "Tarefas", notas: "Notas", frase: "Frase do rodapé",
};
const BUSCADORES = {
  duckduckgo: ["DuckDuckGo", "https://duckduckgo.com/?q=%s"],
  google: ["Google", "https://www.google.com/search?q=%s"],
  brave: ["Brave", "https://search.brave.com/search?q=%s"],
  personalizado: ["Personalizado", ""],
};
const FONTES = {
  outfit: ['Outfit', '"Outfit", "Noto Sans", system-ui, sans-serif'],
  sistema: ['Do sistema', 'system-ui, "Noto Sans", sans-serif'],
  serifa: ['Serifa', '"Noto Serif", Georgia, serif'],
  mono: ['Monoespaçada', '"JetBrains Mono", "Noto Sans Mono", monospace'],
};

const PADRAO = {
  estilo: "elegante",                                   // elegante | minimalista
  fundo: { ajuste: "preencher", desfoque: 6, escurecer: 45, estrelas: true },
  cor: { modo: "azul", personalizada: "#7aa7ff", indiceImagem: 0 },
  vidro: { opacidade: 42, raio: 18, fosco: false },
  itens: {
    ordem: ["saudacao", "relogio", "busca", "atalhos", "tarefas", "notas", "frase"],
    visiveis: { saudacao: true, relogio: true, busca: true, atalhos: true, tarefas: true, notas: true, frase: true },
    botoesCor: true,
  },
  layout: {
    relogio: 7, porLinha: 6, painel: "centro", alinhamento: "centro", altura: 45, largura: 46, escala: 100,
  },
  avatar: { fonte: "sistema", tamanho: 64, borda: true, visivel: true },
  textos: {
    nome: "",
    saudacoes: { madrugada: "Boa madrugada, {nome}", manha: "Bom dia, {nome}", tarde: "Boa tarde, {nome}", noite: "Boa noite, {nome}" },
    frases: [
      "Devagar também é caminho.",
      "Uma coisa de cada vez.",
      "O céu não tem pressa, e mesmo assim as estrelas chegam.",
      "Feito é melhor que perfeito.",
      "Respira. Você está indo bem.",
    ],
    formato24: true, segundos: false, data: "longa", fonte: "outfit", tamanho: 100,
  },
  busca: { buscador: "duckduckgo", personalizado: "", novaAba: false },
};
const ATALHOS_PADRAO = [
  { nome: "YouTube", url: "https://www.youtube.com", icone: "favicon" },
  { nome: "GitHub", url: "https://github.com", icone: "favicon" },
  { nome: "Wikipédia", url: "https://pt.wikipedia.org", icone: "favicon" },
  { nome: "Gmail", url: "https://mail.google.com", icone: "favicon" },
  { nome: "Notícias", url: "https://news.google.com/?hl=pt-BR", icone: "letras" },
  { nome: "Mapas", url: "https://www.openstreetmap.org", icone: "letras" },
];

// ------------------------------------------------------------------ armazenamento
const ler = (k, padrao) => {
  try { const v = localStorage.getItem(CHAVE + k); return v === null ? padrao : JSON.parse(v); }
  catch { return padrao; }
};
// O Firefox pode recusar o armazenamento da página (dados de sites bloqueados, janela privativa…):
// aí tudo continua funcionando, mas só até fechar a aba, e o painel avisa.
const ARMAZENA = (() => {
  try { const k = CHAVE + "teste"; localStorage.setItem(k, "1"); const ok = localStorage.getItem(k) === "1"; localStorage.removeItem(k); return ok; }
  catch { return false; }
})();
const gravar = (k, v) => {
  if (!ARMAZENA) return false;
  try { localStorage.setItem(CHAVE + k, JSON.stringify(v)); return true; }
  catch (e) { aviso("Não deu para guardar: " + (e.name === "QuotaExceededError" ? "imagem grande demais" : e.message)); return false; }
};
const clonar = (o) => JSON.parse(JSON.stringify(o));
function mesclar(base, extra) {                         // extra por cima de base, só com chaves conhecidas
  if (Array.isArray(base)) return Array.isArray(extra) ? extra : base;
  if (base && typeof base === "object") {
    const r = {};
    for (const k of Object.keys(base)) r[k] = extra && k in extra ? mesclar(base[k], extra[k]) : clonar(base[k]);
    return r;
  }
  return extra === undefined || typeof extra !== typeof base ? base : extra;
}

let cfg = mesclar(PADRAO, ler("config", {}));
let atalhos = ler("atalhos", null) || clonar(ATALHOS_PADRAO);
let tarefas = ler("tarefas", []);
let imagens = ler("imagens", {});                      // { fundo, avatar, paleta } escolhidos na página
// ordem: completa com itens novos de versões futuras
cfg.itens.ordem = cfg.itens.ordem.filter((k) => k in ITENS).concat(Object.keys(ITENS).filter((k) => !cfg.itens.ordem.includes(k)));

// O app mudou fundo/avatar depois da última visita: o que ele escolheu passa a valer.
(function sincronizarComApp() {
  const vistos = ler("app-vistos", {});
  const ev = APP.eventos || {};
  if (ev.fundo && ev.fundo !== vistos.fundo) { delete imagens.fundo; delete imagens.paleta; vistos.fundo = ev.fundo; }
  if (ev.avatar && ev.avatar !== vistos.avatar) {
    if (APP.avatarFonte) cfg.avatar.fonte = APP.avatarFonte;
    delete imagens.avatar; vistos.avatar = ev.avatar;
  }
  gravar("app-vistos", vistos); gravar("imagens", imagens); gravar("config", cfg);
})();

const salvar = () => gravar("config", cfg);
const $ = (s, el = document) => el.querySelector(s);
const el = (tag, props = {}, ...filhos) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k in e && typeof v !== "string") e[k] = v;
    else e.setAttribute(k, v);
  }
  for (const f of filhos) if (f != null) e.append(f);
  return e;
};
let avisoTimer = 0;
function aviso(texto) {
  let a = $("#aviso");
  if (!a) { a = el("div", { id: "aviso", class: "vidro" }); document.body.append(a); }
  a.textContent = texto;
  a.style.cssText = "position:fixed;left:50%;bottom:1.2rem;transform:translateX(-50%);z-index:20;padding:.6rem 1rem;font-size:.9rem";
  clearTimeout(avisoTimer);
  avisoTimer = setTimeout(() => a.remove(), 4000);
}

// ------------------------------------------------------------------ cores
const hex2rgb = (h) => { const n = parseInt(h.replace("#", "").padEnd(6, "0").slice(0, 6), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
const rgb2hex = (r, g, b) => "#" + [r, g, b].map((x) => Math.round(Math.max(0, Math.min(255, x))).toString(16).padStart(2, "0")).join("");
const lum = ([r, g, b]) => {
  const c = [r, g, b].map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const contraste = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
function legivel(hex, minimo = 4.5) {
  // clareia a cor (mistura com branco) até ter contraste com o fundo escuro do vidro
  // clareia mantendo o tom (HSL), sem virar cinza; mesma regra do app (sidera_comum._legivel)
  let [h, s, l] = rgb2hsl(hex2rgb(hex));
  if (s > 0.08) s = Math.max(s, 0.35);
  let rgb = hsl2rgb(h, s, l);
  for (let i = 0; i < 30 && contraste(rgb, FUNDO_ESCURO) < minimo && l < 0.97; i++) { l = Math.min(0.97, l + 0.03); rgb = hsl2rgb(h, s, l); }
  return rgb2hex(...rgb);
}
function rgb2hsl([r, g, b]) {
  r /= 255; g /= 255; b /= 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
  if (!d) return [0, 0, l];
  const s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn);
  const h = mx === r ? ((g - b) / d + (g < b ? 6 : 0)) / 6 : mx === g ? ((b - r) / d + 2) / 6 : ((r - g) / d + 4) / 6;
  return [h, s, l];
}
function hsl2rgb(h, s, l) {
  if (!s) return [l * 255, l * 255, l * 255];
  const q = l < 0.5 ? l * (1 + s) : l + s - l * s, p = 2 * l - q;
  const f = (t) => { t = (t + 1) % 1; return 255 * (t < 1 / 6 ? p + (q - p) * 6 * t : t < 1 / 2 ? q : t < 2 / 3 ? p + (q - p) * (2 / 3 - t) * 6 : p); };
  return [f(h + 1 / 3), f(h), f(h - 1 / 3)];
}
function saturacao([r, g, b]) { return (Math.max(r, g, b) - Math.min(r, g, b)) / 255; }   // croma: preto-azulado não conta como vivo

function paletaDeImagem(src) {
  // só para data: URLs (escolhidas na página); arquivos do app já trazem a paleta pronta
  return new Promise((ok) => {
    const img = new Image();
    img.onload = () => {
      const c = document.createElement("canvas"), w = 64, h = Math.max(1, Math.round(64 * img.height / img.width));
      c.width = w; c.height = h;
      const ctx = c.getContext("2d");
      ctx.drawImage(img, 0, 0, w, h);
      let px;
      try { px = ctx.getImageData(0, 0, w, h).data; } catch { return ok(null); }
      const caixas = new Map();
      let soma = 0, n = 0;
      for (let i = 0; i < px.length; i += 4) {
        const r = px[i], g = px[i + 1], b = px[i + 2];
        soma += lum([r, g, b]); n++;
        const k = (r >> 5) << 6 | (g >> 5) << 3 | (b >> 5);
        const cx = caixas.get(k) || [0, 0, 0, 0];
        cx[0] += r; cx[1] += g; cx[2] += b; cx[3]++;
        caixas.set(k, cx);
      }
      const cores = [...caixas.values()].map(([r, g, b, q]) => ({ rgb: [r / q, g / q, b / q], q }))
        .sort((a, b) => b.q - a.q);
      const escolhidas = [];
      for (const c of cores) {
        if (escolhidas.length >= 6) break;
        if (escolhidas.every((e) => Math.hypot(...e.rgb.map((v, i) => v - c.rgb[i])) > 60)) escolhidas.push(c);
      }
      // a mais viva entre as principais vai primeiro (é a cor de destaque sugerida)
      escolhidas.sort((a, b) => (saturacao(b.rgb) ** 2 * Math.sqrt(b.q)) - (saturacao(a.rgb) ** 2 * Math.sqrt(a.q)));
      ok({ cores: escolhidas.map((c) => legivel(rgb2hex(...c.rgb))), luminancia: soma / n });
    };
    img.onerror = () => ok(null);
    img.src = src;
  });
}
const paletaAtual = () => (imagens.fundo ? imagens.paleta : APP.paleta) || null;

function corDestaque() {
  const p = paletaAtual();
  switch (cfg.cor.modo) {
    case "rosa": return ROSA;
    case "imagem": return p && p.cores && p.cores.length ? p.cores[Math.min(cfg.cor.indiceImagem, p.cores.length - 1)] : AZUL;
    case "personalizada": return cfg.cor.personalizada;
    default: return AZUL;
  }
}

// ------------------------------------------------------------------ aplicar aparência
const raiz = document.documentElement.style;
function fundoAtual() { return imagens.fundo || APP.fundo || ""; }
function avatarAtual() {
  if (!cfg.avatar.visivel || cfg.avatar.fonte === "nenhum") return "";
  if (cfg.avatar.fonte === "imagem") return imagens.avatar || APP.avatarImagem || "";
  return APP.avatarSistema || "";
}

// Fundo desenhado num canvas: o desfoque é calculado uma vez por mudança, e não pelo navegador a cada
// quadro (com filter/backdrop-filter em CSS, mexer num controle travava a página). Desenhar uma imagem
// de outro arquivo no canvas é permitido em file:// (só ler os pixels é que não).
const fundo = (() => {
  const c = $("#fundo"), ctx = c.getContext("2d");
  let src = null, img = null, carregando = false, ultimo = "";
  function desenhar() {
    const W = innerWidth, H = innerHeight, dpr = Math.min(devicePixelRatio || 1, 2);
    const blur = img ? cfg.fundo.desfoque : 0;
    const chave = [src, blur, cfg.fundo.ajuste, W, H, dpr, !!img].join("|");
    if (chave === ultimo) return;
    ultimo = chave;
    const k = blur >= 3 ? 0.5 : 1;                    // desfocado, meia resolução fica igual e custa 1/4
    c.width = Math.round(W * dpr * k); c.height = Math.round(H * dpr * k);
    ctx.setTransform(dpr * k, 0, 0, dpr * k, 0, 0);
    ctx.filter = "none";
    if (!img) {
      const g = ctx.createRadialGradient(W * .3, H * .2, 0, W * .3, H * .2, Math.hypot(W, H) * .85);
      g.addColorStop(0, "#16203d"); g.addColorStop(.45, "#0b1022"); g.addColorStop(1, "#05070f");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      return;
    }
    ctx.fillStyle = "#05070f"; ctx.fillRect(0, 0, W, H);
    const iw = img.naturalWidth, ih = img.naturalHeight;
    const s = cfg.fundo.ajuste === "ajustar" ? Math.min(W / iw, H / ih) : cfg.fundo.ajuste === "centralizar" ? 1 : Math.max(W / iw, H / ih);
    let w = iw * s, h = ih * s;
    const m = cfg.fundo.ajuste === "preencher" ? blur * 2 : 0;   // sobra fora da tela: a borda do desfoque não clareia
    ctx.filter = blur ? `blur(${blur * dpr * k}px)` : "none";
    ctx.drawImage(img, (W - w) / 2 - m, (H - h) / 2 - m, w + 2 * m, h + 2 * m);
    ctx.filter = "none";
  }
  let tRedim = 0;
  addEventListener("resize", () => { clearTimeout(tRedim); tRedim = setTimeout(desenhar, 120); });
  return {
    atualizar() {
      const s = fundoAtual();
      if (s !== src) {
        src = s; img = null; ultimo = "";
        if (s) {
          carregando = true;
          const im = new Image();
          im.onload = () => { if (src !== s) return; img = im; carregando = false; ultimo = ""; desenhar(); };
          im.onerror = () => { if (src === s) { carregando = false; desenhar(); } };
          im.src = s;
        }
      }
      if (!carregando || !src) desenhar();
    },
  };
})();

function aplicarAparencia() {
  const src = fundoAtual();
  fundo.atualizar();
  document.body.classList.toggle("minimalista", cfg.estilo === "minimalista");
  document.body.classList.toggle("fosco", cfg.vidro.fosco && cfg.estilo !== "minimalista");
  raiz.setProperty("--escurecer", src ? cfg.fundo.escurecer / 100 : 0);
  // proteção extra atrás do texto se a imagem for clara (o texto continua legível com qualquer fundo)
  const p = paletaAtual(), l = src && p && typeof p.luminancia === "number" ? p.luminancia : 0;
  raiz.setProperty("--protecao", Math.max(0, Math.min(0.6, (l - 0.25) * 1.4)).toFixed(2));

  const cor = corDestaque(), texto = legivel(cor), [r, g, b] = hex2rgb(cor);
  raiz.setProperty("--destaque", cor);
  raiz.setProperty("--destaque-texto", texto);
  raiz.setProperty("--destaque-fundo", `rgba(${r},${g},${b},.2)`);
  if (p && p.cores) p.cores.slice(0, 3).forEach((c, i) => raiz.setProperty(`--img${i + 1}`, c));
  const op = Math.max(cfg.vidro.opacidade, Math.round(l * 60)) / 100;      // vidro mais denso em imagem clara
  raiz.setProperty("--vidro", `rgba(14,18,32,${op})`);
  raiz.setProperty("--raio", cfg.vidro.raio + "px");

  raiz.setProperty("--escala", cfg.layout.escala / 100);
  raiz.setProperty("--tam-texto", cfg.textos.tamanho / 100);
  raiz.setProperty("--relogio", cfg.layout.relogio + "rem");
  raiz.setProperty("--por-linha", cfg.layout.porLinha);
  raiz.setProperty("--largura", cfg.layout.largura + "rem");
  raiz.setProperty("--altura-a", cfg.layout.altura / 100);
  raiz.setProperty("--altura-b", 1 - cfg.layout.altura / 100);
  raiz.setProperty("--avatar", cfg.avatar.tamanho + "px");
  raiz.setProperty("--fonte", (FONTES[cfg.textos.fonte] || FONTES.outfit)[1]);

  document.querySelectorAll("#cores-rapidas button").forEach((b) => b.classList.toggle("ativo", b.dataset.cor === cfg.cor.modo));
  $("#cores-rapidas").hidden = !cfg.itens.botoesCor;
  $("#cores-rapidas").style.display = cfg.itens.botoesCor ? "" : "none";
  estrelas.ligar(cfg.fundo.estrelas);

  const av = $("#avatar"), asrc = avatarAtual();
  av.onerror = () => { av.hidden = true; };
  av.hidden = !asrc;
  if (asrc && av.getAttribute("src") !== asrc) av.src = asrc;
  av.classList.toggle("borda", cfg.avatar.borda);
}

function aplicarLayout() {
  const palco = $("#palco"), central = $("#central"), lateral = $("#lateral");
  palco.className = cfg.layout.alinhamento === "centro" ? "" : cfg.layout.alinhamento;
  if (cfg.layout.painel !== "centro") palco.classList.add("lateral-" + cfg.layout.painel);
  // tira os "pares" antigos e recoloca cada bloco na ordem
  central.querySelectorAll(".par").forEach((p) => { p.replaceWith(...p.children); });
  const blocos = Object.fromEntries([...document.querySelectorAll("[data-item]")].map((b) => [b.dataset.item, b]));
  const noLado = (k) => cfg.layout.painel !== "centro" && (k === "tarefas" || k === "notas");
  const ordem = cfg.itens.ordem;
  for (let i = 0; i < ordem.length; i++) {
    const k = ordem[i], b = blocos[k];
    b.hidden = !cfg.itens.visiveis[k];
    if (noLado(k)) { lateral.append(b); continue; }
    const prox = ordem[i + 1];
    if ((k === "tarefas" || k === "notas") && (prox === "tarefas" || prox === "notas") && prox !== k
        && cfg.itens.visiveis[k] && cfg.itens.visiveis[prox]) {
      central.append(el("div", { class: "par" }, b, blocos[prox])); i++; continue;
    }
    central.append(b);
  }
}

// ------------------------------------------------------------------ relógio, saudação, data, frase
function nomeUsuario() { return (cfg.textos.nome || APP.nome || "").trim(); }
function periodo(h) { return h < 5 ? "madrugada" : h < 12 ? "manha" : h < 18 ? "tarde" : "noite"; }
function atualizarHora() {
  const d = new Date(), h = d.getHours(), m = String(d.getMinutes()).padStart(2, "0");
  const rel = $("#relogio");
  rel.textContent = "";
  let hh = h;
  if (!cfg.textos.formato24) hh = h % 12 || 12;
  rel.append(String(cfg.textos.formato24 ? hh : hh).padStart(cfg.textos.formato24 ? 2 : 1, "0") + ":" + m);
  if (cfg.textos.segundos) rel.append(el("span", { class: "seg" }, ":" + String(d.getSeconds()).padStart(2, "0")));
  if (!cfg.textos.formato24) rel.append(el("small", {}, h < 12 ? "AM" : "PM"));

  const modelo = cfg.textos.saudacoes[periodo(h)] || "", nome = nomeUsuario();
  const sa = $("#saudacao");
  sa.textContent = "";
  const partes = (nome ? modelo : modelo.replace(/,?\s*\{nome\}/g, "")).split("{nome}");
  partes.forEach((p, i) => { sa.append(p); if (i < partes.length - 1) sa.append(el("b", {}, nome)); });

  const opcoes = {
    longa: { weekday: "long", day: "numeric", month: "long", year: "numeric" },
    media: { weekday: "short", day: "numeric", month: "short" },
    curta: { day: "2-digit", month: "2-digit", year: "numeric" },
    semana: { weekday: "long", day: "numeric", month: "long" },
  }[cfg.textos.data] || {};
  $("#data").textContent = new Intl.DateTimeFormat("pt-BR", opcoes).format(d);
}
function sortearFrase() {
  const lista = cfg.textos.frases.filter((f) => f.trim());
  $("#frase").textContent = lista.length ? lista[Math.floor(Math.random() * lista.length)] : "";
}
let relogioTimer = 0;
function iniciarRelogio() {
  clearTimeout(relogioTimer);
  const passo = () => { atualizarHora(); relogioTimer = setTimeout(passo, cfg.textos.segundos ? 1000 - Date.now() % 1000 : 60000 - Date.now() % 60000); };
  passo();
}

// ------------------------------------------------------------------ busca
function buscadorAtual() {
  const b = cfg.busca.buscador;
  if (b === "personalizado" && cfg.busca.personalizado.includes("%s")) {
    let nome = "Personalizado";
    try { nome = new URL(cfg.busca.personalizado.replace("%s", "x")).hostname.replace(/^www\./, ""); } catch {}
    return [nome, cfg.busca.personalizado];
  }
  return BUSCADORES[b] && BUSCADORES[b][1] ? BUSCADORES[b] : BUSCADORES.duckduckgo;
}
$("#busca").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = $("#busca-texto").value.trim();
  if (!q) return;
  // parece endereço (sem espaço, com ponto): vai direto
  if (/^(https?:\/\/)?[^\s/]+\.[a-z]{2,}(\/\S*)?$/i.test(q)) {
    location.href = /^https?:\/\//i.test(q) ? q : "https://" + q;
    return;
  }
  location.href = buscadorAtual()[1].replace("%s", encodeURIComponent(q));
});
function atualizarBusca() {
  $("#busca-nome").textContent = buscadorAtual()[0];
  $("#busca-texto").placeholder = "Buscar com " + buscadorAtual()[0];
}

// ------------------------------------------------------------------ atalhos
function urlSegura(u) {
  u = (u || "").trim();
  if (!u) return "";
  if (!/^[a-z][a-z0-9+.-]*:/i.test(u)) u = "https://" + u;
  try { const x = new URL(u); return ["http:", "https:", "file:", "ftp:"].includes(x.protocol) ? x.href : ""; }
  catch { return ""; }
}
function letras(nome) {
  const p = nome.trim().split(/\s+/).filter(Boolean);
  return (p.length > 1 ? p[0][0] + p[1][0] : (p[0] || "?").slice(0, 2)).toUpperCase();
}
function iconeAtalho(a) {
  const caixa = el("span", { class: "icone" }, letras(a.nome));
  if (a.icone === "favicon") {
    try {
      const u = new URL(a.url);
      if (u.protocol.startsWith("http")) {
        // pede o ícone ao próprio site (nenhum serviço de terceiros); sem ícone, ficam as letras
        const img = el("img", { alt: "", src: `${u.origin}/favicon.ico`, referrerpolicy: "no-referrer" });
        img.onload = () => { if (img.naturalWidth > 1) { caixa.textContent = ""; caixa.append(img); } };
      }
    } catch {}
  }
  return caixa;
}
let arrastado = -1;
function desenharAtalhos() {
  const g = $("#atalhos");
  g.textContent = "";
  atalhos.forEach((a, i) => {
    const item = el("a", {
      class: "atalho vidro", href: a.url, draggable: true, title: a.url,
      target: cfg.busca.novaAba ? "_blank" : "_self", rel: "noopener noreferrer",
    }, iconeAtalho(a), el("span", { class: "nome" }, a.nome),
    el("span", { class: "acoes" },
      el("button", { title: "Editar", "aria-label": "Editar " + a.nome, onclick: (e) => { e.preventDefault(); editarAtalho(i); } }, "✎"),
      el("button", { title: "Remover", "aria-label": "Remover " + a.nome, onclick: (e) => { e.preventDefault(); removerAtalho(i); } }, "✕")));
    item.addEventListener("dragstart", (e) => { arrastado = i; item.classList.add("arrastando"); e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(i)); });
    item.addEventListener("dragend", () => { item.classList.remove("arrastando"); g.querySelectorAll(".alvo").forEach((x) => x.classList.remove("alvo")); });
    item.addEventListener("dragover", (e) => { if (arrastado < 0) return; e.preventDefault(); item.classList.add("alvo"); });
    item.addEventListener("dragleave", () => item.classList.remove("alvo"));
    item.addEventListener("drop", (e) => {
      e.preventDefault();
      if (arrastado < 0 || arrastado === i) return;
      const [m] = atalhos.splice(arrastado, 1);
      atalhos.splice(i, 0, m);
      arrastado = -1;
      gravar("atalhos", atalhos); desenharAtalhos();
    });
    g.append(item);
  });
  let novo = $("#atalho-novo");
  if (!novo) {
    novo = el("button", { id: "atalho-novo", class: "vidro", onclick: () => editarAtalho(-1) }, "+ Adicionar atalho");
    g.after(novo);
  }
  novo.classList.toggle("sempre", !atalhos.length);
}
function editarAtalho(i) {
  const d = $("#dlg-atalho"), f = $("form", d), a = atalhos[i] || { nome: "", url: "", icone: "favicon" };
  $("#dlg-atalho-titulo").textContent = i < 0 ? "Novo atalho" : "Editar atalho";
  f.nome.value = a.nome; f.url.value = a.url; f.icone.value = a.icone;
  d.onclose = () => {
    if (d.returnValue !== "ok") return;
    const url = urlSegura(f.url.value);
    if (!url) { aviso("Endereço inválido"); return; }
    const novo = { nome: f.nome.value.trim().slice(0, 40) || new URL(url).hostname, url, icone: f.icone.value };
    if (i < 0) atalhos.push(novo); else atalhos[i] = novo;
    gravar("atalhos", atalhos); desenharAtalhos();
  };
  d.returnValue = "";
  d.showModal();
}
function removerAtalho(i) {
  const [r] = atalhos.splice(i, 1);
  gravar("atalhos", atalhos); desenharAtalhos();
  aviso(`“${r.nome}” removido`);
}

// ------------------------------------------------------------------ tarefas e notas
function desenharTarefas() {
  const ul = $("#tarefas");
  ul.textContent = "";
  if (!tarefas.length) ul.append(el("li", { class: "vazio" }, "Nada por aqui."));
  tarefas.forEach((t, i) => {
    const ck = el("input", { type: "checkbox", checked: !!t.feita, "aria-label": "Concluída" });
    ck.addEventListener("change", () => { t.feita = ck.checked; gravar("tarefas", tarefas); desenharTarefas(); });
    ul.append(el("li", { class: t.feita ? "feita" : "" }, ck, el("span", {}, t.texto),
      el("button", { title: "Apagar", "aria-label": "Apagar tarefa", onclick: () => { tarefas.splice(i, 1); gravar("tarefas", tarefas); desenharTarefas(); } }, "✕")));
  });
}
$("#tarefa-nova").addEventListener("submit", (e) => {
  e.preventDefault();
  const inp = $("input", e.target), t = inp.value.trim();
  if (!t) return;
  tarefas.push({ texto: t.slice(0, 300), feita: false });
  inp.value = "";
  gravar("tarefas", tarefas); desenharTarefas();
});
const notas = $("#notas");
notas.value = ler("notas", "");
let notasTimer = 0;
notas.addEventListener("input", () => { clearTimeout(notasTimer); notasTimer = setTimeout(() => gravar("notas", notas.value), 400); });

// ------------------------------------------------------------------ estrelas
const estrelas = (() => {
  const c = $("#estrelas"), ctx = c.getContext("2d");
  let lista = [], ligado = false, quadro = 0;
  const parado = matchMedia("(prefers-reduced-motion: reduce)").matches;
  function medir() {
    const dpr = devicePixelRatio || 1;
    c.width = innerWidth * dpr; c.height = innerHeight * dpr;
    c.style.width = innerWidth + "px"; c.style.height = innerHeight + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const n = Math.round(innerWidth * innerHeight / 9000);          // discreto: ~230 em 1920×1080
    lista = Array.from({ length: n }, () => ({
      x: Math.random() * innerWidth, y: Math.random() * innerHeight,
      r: Math.random() < 0.08 ? 1.3 + Math.random() * 0.6 : 0.4 + Math.random() * 0.7,
      a: 0.25 + Math.random() * 0.6, v: 0.4 + Math.random() * 1.4, f: Math.random() * Math.PI * 2,
    }));
  }
  function desenhar(t) {
    ctx.clearRect(0, 0, innerWidth, innerHeight);
    for (const s of lista) {
      const brilho = parado ? s.a : s.a * (0.55 + 0.45 * Math.sin(t / 1000 * s.v + s.f));
      ctx.globalAlpha = brilho;
      ctx.fillStyle = "#e8eeff";
      ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2); ctx.fill();
    }
    if (ligado && !parado) quadro = requestAnimationFrame(desenhar);
  }
  addEventListener("resize", () => { if (ligado) { medir(); desenhar(performance.now()); } });
  return {
    ligar(sim) {
      if (sim === ligado) return;
      ligado = sim;
      cancelAnimationFrame(quadro);
      if (sim) { medir(); quadro = requestAnimationFrame(desenhar); } else ctx.clearRect(0, 0, c.width, c.height);
    },
  };
})();

// ------------------------------------------------------------------ imagens escolhidas na página
function escolherImagem(lado, max) {
  return new Promise((ok) => {
    const inp = $("#arquivo");
    inp.accept = "image/*";
    inp.value = "";
    inp.onchange = () => {
      const f = inp.files[0];
      if (!f) return ok(null);
      const url = URL.createObjectURL(f), img = new Image();
      img.onload = () => {
        // reduz e recomprime: cabe no localStorage (≈5 MB) e o canvas pode ler (data:)
        const k = Math.min(1, max / Math.max(img.width, img.height));
        const c = document.createElement("canvas");
        c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
        if (lado) { const m = Math.min(img.width, img.height); c.width = c.height = Math.min(max, m);
          c.getContext("2d").drawImage(img, (img.width - m) / 2, (img.height - m) / 2, m, m, 0, 0, c.width, c.height); }
        else c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        ok(c.toDataURL("image/jpeg", 0.86));
      };
      img.onerror = () => { aviso("Não consegui abrir essa imagem"); ok(null); };
      img.src = url;
    };
    inp.click();
  });
}

// ------------------------------------------------------------------ painel de configurações
const painel = $("#config"), corpo = $("#config-corpo");
let abaAtual = "fundo";
function abrirConfig() { document.body.classList.add("config-aberta"); painel.classList.add("aberto"); $("#veu").classList.add("aberto"); painel.setAttribute("aria-hidden", "false"); desenharEstilo(); desenharAba(); }
function fecharConfig() {
  document.body.classList.remove("config-aberta"); painel.classList.remove("aberto"); $("#veu").classList.remove("aberto"); painel.setAttribute("aria-hidden", "true");
  if (location.hash.startsWith("#config")) history.replaceState(null, "", location.pathname);
}
$("#abrir-config").onclick = abrirConfig;
$("#pronto").onclick = fecharConfig;
$("#veu").onclick = fecharConfig;
addEventListener("keydown", (e) => { if (e.key === "Escape" && painel.classList.contains("aberto") && !document.querySelector("dialog[open]")) fecharConfig(); });
document.querySelectorAll("#config nav button").forEach((b) => b.onclick = () => {
  abaAtual = b.dataset.aba;
  document.querySelectorAll("#config nav button").forEach((x) => x.setAttribute("aria-selected", x === b));
  desenharAba();
});
$("#restaurar").onclick = () => {
  if (!confirm("Restaurar o padrão de aparência, layout, textos e busca?\nAtalhos, tarefas e notas ficam como estão.")) return;
  cfg = clonar(PADRAO);
  imagens = {};
  gravar("imagens", imagens);
  tudo(); desenharEstilo(); desenharAba();
  aviso("Padrão restaurado");
};

// Mexer num controle aplica no próximo quadro (vários movimentos viram um só) e grava 300 ms depois.
const PADRAO_PARTES = ["aparencia", "layout", "relogio", "busca"];
let pendentes = new Set(), quadroAplicar = 0, salvarTimer = 0;
function aplicar(partes) {
  partes.forEach((p) => pendentes.add(p));
  if (quadroAplicar) return;
  quadroAplicar = requestAnimationFrame(() => {
    quadroAplicar = 0;
    const p = pendentes; pendentes = new Set();
    if (p.has("aparencia")) aplicarAparencia();
    if (p.has("layout")) aplicarLayout();
    if (p.has("relogio")) iniciarRelogio();
    if (p.has("busca")) atualizarBusca();
    if (p.has("atalhos")) desenharAtalhos();
    if (p.has("frase")) sortearFrase();
  });
}
function salvarLogo() { clearTimeout(salvarTimer); salvarTimer = setTimeout(() => { salvarTimer = 0; salvar(); }, 300); }
addEventListener("pagehide", () => { if (salvarTimer) { clearTimeout(salvarTimer); salvar(); } });
function mudou(fn, partes = PADRAO_PARTES) { return (v) => { fn(v); salvarLogo(); aplicar(partes); }; }
const grupo = (t) => el("div", { class: "grupo" }, t);
const rotulo = (t, sub) => el("span", {}, t, sub ? el("small", {}, sub) : null);
function chave(t, valor, fn, sub) {
  return el("label", { class: "linha" }, rotulo(t, sub),
    el("input", { type: "checkbox", class: "chave", checked: valor, onchange: (e) => mudou(fn)(e.target.checked) }));
}
// Controle deslizante próprio (o <input type="range"> dentro do painel não arrastava em alguns Firefox):
// segue o ponteiro com setPointerCapture, aceita clique na trilha, setas, PageUp/PageDown, Home/End.
function deslizar(t, valor, min, max, passo, sufixo, fn) {
  const out = el("output", {}, valor + sufixo);
  const cheia = el("span", { class: "cheia" }), bolinha = el("span", { class: "bolinha" });
  const s = el("div", { class: "deslizador", role: "slider", tabindex: 0, "aria-label": t,
    "aria-valuemin": min, "aria-valuemax": max }, el("span", { class: "trilho" }, cheia), bolinha);
  let v = valor;
  const mostrar = () => {
    const f = (v - min) / (max - min) * 100;
    cheia.style.width = f + "%"; bolinha.style.left = f + "%";
    s.setAttribute("aria-valuenow", v); s.setAttribute("aria-valuetext", v + sufixo); out.value = v + sufixo;
  };
  const definir = (n) => {
    n = Math.min(max, Math.max(min, min + Math.round((n - min) / passo) * passo));
    n = Number(n.toFixed(3));
    if (n === v) return;
    v = n; mostrar(); mudou(fn)(v);
  };
  const peloX = (x) => { const r = s.getBoundingClientRect(); definir(min + (x - r.left) / r.width * (max - min)); };
  s.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    e.preventDefault(); s.focus();
    try { s.setPointerCapture(e.pointerId); } catch {}
    s.classList.add("ativo"); peloX(e.clientX);
  });
  s.addEventListener("pointermove", (e) => { if (s.classList.contains("ativo")) peloX(e.clientX); });
  const soltar = () => s.classList.remove("ativo");
  s.addEventListener("pointerup", soltar);
  s.addEventListener("pointercancel", soltar);
  s.addEventListener("lostpointercapture", soltar);
  s.addEventListener("keydown", (e) => {
    const d = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -10, PageUp: 10 }[e.key];
    if (d) definir(v + d * passo);
    else if (e.key === "Home") definir(min);
    else if (e.key === "End") definir(max);
    else return;
    e.preventDefault();
  });
  mostrar();
  return el("div", { class: "linha" }, rotulo(t), s, out);
}
function escolha(t, valor, opcoes, fn, sub, partes) {
  const s = el("select", { onchange: (e) => mudou(fn, partes)(e.target.value) },
    ...opcoes.map(([v, n]) => el("option", { value: v, selected: v === valor }, n)));
  return el("label", { class: "linha" }, rotulo(t, sub), s);
}
function texto(t, valor, fn, ph = "", tipo = "text") {
  return el("label", { class: "linha" }, rotulo(t),
    el("input", { type: tipo, value: valor, placeholder: ph, oninput: (e) => mudou(fn)(e.target.value) }));
}

const ABAS = {
  fundo() {
    const src = fundoAtual(), p = paletaAtual();
    const previa = el("div", { class: "previa-img" });
    if (src) previa.style.backgroundImage = `url("${src.replace(/"/g, "%22")}")`;
    const origem = imagens.fundo ? "escolhida nesta página" : APP.fundo ? "escolhida no app Sidera" : "nenhuma (céu do Sidera)";
    const cores = el("div", { class: "amostras" });
    ((p && p.cores) || []).forEach((c, i) => cores.append(el("button", {
      title: c, style: `background:${c}`, class: cfg.cor.modo === "imagem" && cfg.cor.indiceImagem === i ? "ativo" : "",
      onclick: () => { cfg.cor.modo = "imagem"; cfg.cor.indiceImagem = i; salvar(); aplicar(["aparencia"]); desenharAba(); },
    })));
    return [
      grupo("Imagem de fundo"), previa,
      el("p", { class: "nota" }, "Atual: " + origem + ". Pelo app Sidera (Navegador → Trocar fundo) a imagem vale também depois de limpar o navegador."),
      el("div", { class: "botoes", style: "justify-content:flex-start" },
        el("button", { onclick: async () => {
          const d = await escolherImagem(false, 2200);
          if (!d) return;
          imagens.fundo = d; imagens.paleta = await paletaDeImagem(d);
          if (!gravar("imagens", imagens)) { delete imagens.fundo; delete imagens.paleta; }
          tudo(); desenharAba();
        } }, "Trocar imagem"),
        imagens.fundo ? el("button", { onclick: () => { delete imagens.fundo; delete imagens.paleta; gravar("imagens", imagens); tudo(); desenharAba(); } },
          APP.fundo ? "Voltar à do app" : "Tirar imagem") : null),
      escolha("Ajuste", cfg.fundo.ajuste, [["preencher", "Preencher"], ["ajustar", "Ajustar"], ["centralizar", "Centralizar"]], (v) => cfg.fundo.ajuste = v),
      deslizar("Desfoque", cfg.fundo.desfoque, 0, 30, 1, " px", (v) => cfg.fundo.desfoque = v),
      deslizar("Escurecimento", cfg.fundo.escurecer, 0, 90, 1, " %", (v) => cfg.fundo.escurecer = v),
      chave("Estrelas animadas", cfg.fundo.estrelas, (v) => cfg.fundo.estrelas = v, "por cima da imagem"),
      grupo("Cor de destaque"),
      escolha("Modo", cfg.cor.modo, [["azul", "Azul"], ["rosa", "Rosa"], ["imagem", "Da imagem"], ["personalizada", "Personalizada"]],
        (v) => { cfg.cor.modo = v; setTimeout(desenharAba); }),
      cfg.cor.modo === "personalizada" ? el("label", { class: "linha" }, rotulo("Cor personalizada"),
        el("input", { type: "color", value: cfg.cor.personalizada, oninput: (e) => mudou((v) => cfg.cor.personalizada = v)(e.target.value) })) : null,
      el("div", { class: "linha bloco" }, rotulo("Cores da imagem", p ? "clique para usar como destaque" : "escolha uma imagem de fundo"), cores),
      el("p", { class: "nota" }, "Qualquer cor é clareada o quanto for preciso para o texto continuar legível."),
      grupo("Vidro"),
      deslizar("Transparência (opacidade)", cfg.vidro.opacidade, 10, 90, 1, " %", (v) => cfg.vidro.opacidade = v),
      deslizar("Arredondamento", cfg.vidro.raio, 0, 32, 1, " px", (v) => cfg.vidro.raio = v),
      chave("Vidro fosco", cfg.vidro.fosco, (v) => cfg.vidro.fosco = v, "desfoca o que está atrás dos cartões; mais pesado"),
    ];
  },
  layout() {
    const lista = el("ul", { class: "ordem" });
    let de = -1;
    cfg.itens.ordem.forEach((k, i) => {
      const li = el("li", { draggable: true },
        el("span", { class: "puxador", "aria-hidden": "true" }, "⠿"),
        el("input", { type: "checkbox", class: "chave", checked: cfg.itens.visiveis[k], "aria-label": "Mostrar " + ITENS[k],
          onchange: (e) => mudou((v) => cfg.itens.visiveis[k] = v)(e.target.checked) }),
        el("span", {}, ITENS[k]),
        el("button", { title: "Subir", "aria-label": "Subir", onclick: () => mover(i, i - 1) }, "▲"),
        el("button", { title: "Descer", "aria-label": "Descer", onclick: () => mover(i, i + 1) }, "▼"));
      li.addEventListener("dragstart", () => { de = i; li.classList.add("arrastando"); });
      li.addEventListener("dragend", () => li.classList.remove("arrastando"));
      li.addEventListener("dragover", (e) => e.preventDefault());
      li.addEventListener("drop", (e) => { e.preventDefault(); if (de >= 0) mover(de, i); });
      lista.append(li);
    });
    function mover(a, b) {
      if (b < 0 || b >= cfg.itens.ordem.length || a === b) return;
      const [x] = cfg.itens.ordem.splice(a, 1);
      cfg.itens.ordem.splice(b, 0, x);
      salvar(); tudo(); desenharAba();
    }
    return [
      grupo("Itens (arraste ou use as setas)"), lista,
      chave("Avatar", cfg.avatar.visivel, (v) => cfg.avatar.visivel = v, "ao lado da saudação"),
      chave("Botões de cor no topo", cfg.itens.botoesCor, (v) => cfg.itens.botoesCor = v),
      grupo("Tamanhos e posição"),
      deslizar("Tamanho do relógio", cfg.layout.relogio, 3, 14, 0.5, " rem", (v) => cfg.layout.relogio = v),
      deslizar("Atalhos por linha", cfg.layout.porLinha, 3, 10, 1, "", (v) => cfg.layout.porLinha = v),
      escolha("Tarefas e notas", cfg.layout.painel, [["centro", "No bloco central"], ["esquerda", "Coluna à esquerda"], ["direita", "Coluna à direita"]], (v) => cfg.layout.painel = v),
      escolha("Posição do bloco central", cfg.layout.alinhamento, [["esquerda", "Esquerda"], ["centro", "Centro"], ["direita", "Direita"]], (v) => cfg.layout.alinhamento = v),
      deslizar("Altura do bloco central", cfg.layout.altura, 0, 100, 1, " %", (v) => cfg.layout.altura = v),
      deslizar("Largura do bloco central", cfg.layout.largura, 28, 80, 1, " rem", (v) => cfg.layout.largura = v),
      deslizar("Escala geral", cfg.layout.escala, 60, 160, 5, " %", (v) => cfg.layout.escala = v),
    ];
  },
  textos() {
    const sa = cfg.textos.saudacoes;
    const frases = el("textarea", { oninput: (e) => mudou((v) => cfg.textos.frases = v.split("\n").map((x) => x.trim()).filter(Boolean), ["frase"])(e.target.value) });
    frases.value = cfg.textos.frases.join("\n");
    return [
      grupo("Você"),
      texto("Nome", cfg.textos.nome, (v) => cfg.textos.nome = v.trim().slice(0, 40), APP.nome || "seu nome"),
      escolha("Avatar", cfg.avatar.fonte, [["sistema", "Avatar do sistema"], ["imagem", "Imagem escolhida"], ["nenhum", "Nenhum"]],
        (v) => { cfg.avatar.fonte = v; setTimeout(desenharAba); },
        cfg.avatar.fonte === "sistema" && !APP.avatarSistema ? "nenhum avatar do sistema encontrado (use o app Sidera)" : ""),
      cfg.avatar.fonte === "imagem" ? el("div", { class: "botoes", style: "justify-content:flex-start;margin:.4rem 0" },
        el("button", { onclick: async () => {
          const d = await escolherImagem(true, 256);
          if (!d) return;
          imagens.avatar = d;
          if (!gravar("imagens", imagens)) delete imagens.avatar;
          tudo();
        } }, "Escolher imagem")) : null,
      deslizar("Tamanho do avatar", cfg.avatar.tamanho, 32, 160, 4, " px", (v) => cfg.avatar.tamanho = v),
      chave("Borda na cor de destaque", cfg.avatar.borda, (v) => cfg.avatar.borda = v),
      grupo("Saudações ({nome} vira o seu nome)"),
      texto("Madrugada (0h–5h)", sa.madrugada, (v) => sa.madrugada = v),
      texto("Manhã (5h–12h)", sa.manha, (v) => sa.manha = v),
      texto("Tarde (12h–18h)", sa.tarde, (v) => sa.tarde = v),
      texto("Noite (18h–24h)", sa.noite, (v) => sa.noite = v),
      grupo("Frases do rodapé (uma por linha, sorteada a cada aba)"),
      el("div", { class: "linha bloco" }, frases),
      grupo("Relógio e data"),
      escolha("Formato da hora", cfg.textos.formato24 ? "24" : "12", [["24", "24 horas"], ["12", "12 horas (AM/PM)"]], (v) => cfg.textos.formato24 = v === "24"),
      chave("Mostrar segundos", cfg.textos.segundos, (v) => cfg.textos.segundos = v),
      escolha("Data", cfg.textos.data, [["longa", "Sábado, 20 de dezembro de 2026"], ["semana", "Sábado, 20 de dezembro"], ["media", "Sáb., 20 de dez."], ["curta", "20/12/2026"]], (v) => cfg.textos.data = v),
      grupo("Fonte"),
      escolha("Fonte", cfg.textos.fonte, Object.entries(FONTES).map(([k, [n]]) => [k, n]), (v) => cfg.textos.fonte = v),
      deslizar("Tamanho do texto", cfg.textos.tamanho, 80, 140, 5, " %", (v) => cfg.textos.tamanho = v),
    ];
  },
  busca() {
    return [
      grupo("Busca"),
      escolha("Buscador", cfg.busca.buscador, Object.entries(BUSCADORES).map(([k, [n]]) => [k, n]), (v) => { cfg.busca.buscador = v; setTimeout(desenharAba); }),
      cfg.busca.buscador === "personalizado"
        ? texto("Endereço (%s = termo)", cfg.busca.personalizado, (v) => cfg.busca.personalizado = v, "https://exemplo.com/busca?q=%s", "url") : null,
      cfg.busca.buscador === "personalizado" && !cfg.busca.personalizado.includes("%s")
        ? el("p", { class: "nota" }, "Sem %s no endereço: a busca usa o DuckDuckGo.") : null,
      grupo("Atalhos"),
      escolha("Abrir atalhos", cfg.busca.novaAba ? "nova" : "mesma", [["mesma", "Na mesma aba"], ["nova", "Em nova aba"]], (v) => cfg.busca.novaAba = v === "nova", "", ["atalhos"]),
      el("p", { class: "nota" }, "Para editar um atalho, passe o mouse sobre ele (✎ / ✕); para mudar a ordem, arraste."),
      grupo("Backup"),
      el("p", { class: "nota" }, "Um arquivo JSON com tudo: aparência, textos, atalhos, tarefas, notas e as imagens escolhidas nesta página."),
      el("div", { class: "botoes", style: "justify-content:flex-start" },
        el("button", { onclick: exportar }, "Exportar"),
        el("button", { onclick: importar }, "Importar")),
    ];
  },
};
function escolherEstilo(e) {
  if (e === cfg.estilo) return;
  cfg.estilo = e;
  const v = cfg.itens.visiveis, mostrar = e === "elegante";
  // minimalista: só o essencial (dá para religar cada item em Layout e widgets)
  v.tarefas = v.notas = v.frase = mostrar;
  cfg.itens.botoesCor = mostrar;
  cfg.fundo.estrelas = mostrar;
  salvar(); tudo(); desenharEstilo(); desenharAba();
}
function desenharEstilo() {
  document.querySelectorAll("#estilo button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.estilo === cfg.estilo));
}
document.querySelectorAll("#estilo button").forEach((b) => b.onclick = () => escolherEstilo(b.dataset.estilo));
if (!ARMAZENA) $("#sem-armazenamento").hidden = false;
function desenharAba() {
  const rolagem = corpo.scrollTop;
  corpo.textContent = "";
  corpo.append(...ABAS[abaAtual]().filter(Boolean));
  corpo.scrollTop = rolagem;
}

// ------------------------------------------------------------------ backup
function exportar() {
  const dados = { sidera_nova_aba: 1, exportado: new Date().toISOString(), config: cfg, atalhos, tarefas, notas: notas.value, imagens };
  const a = el("a", { href: URL.createObjectURL(new Blob([JSON.stringify(dados, null, 2)], { type: "application/json" })),
    download: `sidera-nova-aba-${new Date().toISOString().slice(0, 10)}.json` });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function importar() {
  const inp = $("#arquivo");
  inp.accept = "application/json,.json";
  inp.value = "";
  inp.onchange = async () => {
    const f = inp.files[0];
    if (!f) return;
    try {
      const d = JSON.parse(await f.text());
      if (d.sidera_nova_aba !== 1) throw new Error("não é um backup da página do Sidera");
      cfg = mesclar(PADRAO, d.config || {});
      if (Array.isArray(d.atalhos)) atalhos = d.atalhos.filter((a) => a && urlSegura(a.url)).map((a) => ({ nome: String(a.nome || "").slice(0, 40), url: urlSegura(a.url), icone: a.icone === "letras" ? "letras" : "favicon" }));
      if (Array.isArray(d.tarefas)) tarefas = d.tarefas.filter((t) => t && typeof t.texto === "string").map((t) => ({ texto: t.texto.slice(0, 300), feita: !!t.feita }));
      if (typeof d.notas === "string") notas.value = d.notas;
      const im = d.imagens || {}, dataUrl = (s) => typeof s === "string" && /^data:image\/(png|jpe?g|webp|gif);base64,/.test(s);
      imagens = {};
      if (dataUrl(im.fundo)) { imagens.fundo = im.fundo; imagens.paleta = await paletaDeImagem(im.fundo); }
      if (dataUrl(im.avatar)) imagens.avatar = im.avatar;
      salvar(); gravar("atalhos", atalhos); gravar("tarefas", tarefas); gravar("notas", notas.value); gravar("imagens", imagens);
      tudo(); desenharAtalhos(); desenharTarefas(); desenharAba();
      aviso("Configurações importadas");
    } catch (e) { aviso("Não deu para importar: " + e.message); }
  };
  inp.click();
}

// ------------------------------------------------------------------ início
document.querySelectorAll("#cores-rapidas button").forEach((b) => b.onclick = () => {
  cfg.cor.modo = b.dataset.cor; salvar(); aplicar(["aparencia"]);
  if (painel.classList.contains("aberto")) desenharAba();
});
function tudo() { aplicarAparencia(); aplicarLayout(); iniciarRelogio(); atualizarBusca(); desenharAtalhos(); }
tudo();
desenharTarefas();
sortearFrase();
// #config abre o ⚙; #config-layout, #config-textos, #config-busca abrem direto numa aba
function pelaHash() {
  const m = location.hash.match(/^#config(?:-(fundo|layout|textos|busca))?$/);
  if (!m) return;
  if (m[1]) { abaAtual = m[1]; document.querySelectorAll("#config nav button").forEach((x) => x.setAttribute("aria-selected", x.dataset.aba === abaAtual)); }
  abrirConfig();
}
pelaHash();
addEventListener("hashchange", pelaHash);
// Outra aba mudou algo: acompanha.
addEventListener("storage", (e) => {
  if (!e.key || !e.key.startsWith(CHAVE)) return;
  cfg = mesclar(PADRAO, ler("config", {})); atalhos = ler("atalhos", atalhos); tarefas = ler("tarefas", []); imagens = ler("imagens", {});
  if (e.key === CHAVE + "notas" && document.activeElement !== notas) notas.value = ler("notas", "");
  tudo(); desenharTarefas();
});
