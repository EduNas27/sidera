/* Sidera — página inicial do navegador (Firefox e Zen). livre.js cuida das posições e da edição; galeria.js, dos estilos.
 *
 * Tudo o que se ajusta na página fica no localStorage (chaves "sidera-nova-aba:*").
 * O app Sidera grava dados/config.js (window.SIDERA_NOVA_ABA) com fundo, avatar, paleta e nome:
 * a paleta vem pronta porque, em file://, o Firefox não deixa o canvas ler pixels de outro arquivo.
 * Imagens escolhidas aqui na página viram data: URL (essas o canvas lê), e a paleta é feita aqui.
 */
"use strict";

const APP = window.SIDERA_NOVA_ABA || {};
let TEMA = window.SIDERA_TEMA || null, PAPEL = window.SIDERA_PAPEL || {}, ENERGIA = window.SIDERA_ENERGIA || {};
const TEMA_PADRAO = { base: "#0a0e1a", primaria: "#4f8cff", secundaria: "#8fb8ff", texto: "#dce6ff", suave: "#9aa8c9", contorno: "#2a3550" };
const CHAVE = "sidera-nova-aba:";
const AZUL = "#7aa7ff", ROSA = "#ff7aa8";
const FUNDO_ESCURO = [11, 16, 32];                      // fundo de referência para o contraste

const ITENS = {
  saudacao: "Avatar, saudação e data", relogio: "Relógio", busca: "Busca", atalhos: "Atalhos",
  tarefas: "Tarefas", notas: "Notas", frase: "Frase do rodapé",
  vesper: "Vésper", fala: "Fala da Vésper", estrela: "Estrela",
};
// App Sidera, Mascote: a estrela fica no lugar da Vésper, sem falas nem citação. O que a pessoa escolheu para ela fica guardado.
const SEM_ELA = !!VESPER.escondida;
if (SEM_ELA) {
  ITENS.vesper = NOMES_CURTOS.vesper = "Estrela grande";
  document.body.classList.add("sem-ela");
  document.querySelector('#config nav [data-aba="vesper"]').remove();
  for (const [id, resumo] of [["elegante", "Relógio, busca, atalhos e frase"], ["visual-novel", "Os atalhos são as escolhas"], ["yandere", "A paleta rosa, só na página"]])
    if (ESTILOS[id]) ESTILOS[id].resumo = resumo;
  if (ESTILOS.yandere) ESTILOS.yandere.nome = "Rosa escuro";
}
const SOLTOS = ["vesper", "fala", "estrela"];            // só existem no layout livre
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
  estilo: "elegante",                                   // no visual "cartoes": elegante (vidro) | minimalista (sem cartões)
  visual: "cartoes",                                    // cartoes | sidera (cores do tema, céu e planeta)
  movimento: true,
  fundo: { tipo: "imagem", planeta: { x: 50, y: 60, r: 0 }, liso: false, fundura: 0, ajuste: "preencher", desfoque: 6, escurecer: 45, estrelas: true },
  cor: { modo: "azul", personalizada: "#7aa7ff", indiceImagem: 0 },
  vidro: { opacidade: 42, raio: 18, fosco: false },
  itens: {
    ordem: ["saudacao", "relogio", "busca", "atalhos", "tarefas", "notas", "frase"],
    visiveis: { saudacao: true, relogio: true, busca: true, atalhos: true, tarefas: true, notas: true, frase: true, vesper: false, fala: false, estrela: false },
    botoesCor: true,
  },
  layout: {
    modo: "coluna", livre: {}, fechou: {},               // livre: { modulo: {x, y, l, a} } em % da página
    relogio: 7, porLinha: 6, painel: "centro", alinhamento: "centro", altura: 45, largura: 46, escala: 100,
  },
  modulos: {
    saudacao: { formato: "blocos", alinhar: "esquerda" }, // blocos | linha | data | datahora | dia | terminal
    relogio: { alinhar: "esquerda", planeta: false },
    busca: { visual: "barra" },                          // barra | terminal
    atalhos: { visual: "cartoes", icones: "site", max: 0, titulo: "", ligacoes: [], posicoes: [] },  // cartoes | icones | painel | escolhas | lista | estrelas | orbita
    tarefas: { solto: false }, notas: { titulo: "Notas", solto: false },
    frase: { fonte: "lista", grande: false },            // lista (sorteada) | citacao
    vesper: { corte: "busto", roupa: "padrao", pose: "carinhosa" },  // padrao | yandere | data
    fala: { visual: "balao", tom: "normal" },            // balao | caixa | texto
    estrela: {},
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
    citacao: "Solidão entre as estrelas. Dentro de mim mesmo me perdi e, dentro de mim mesmo, hei de me encontrar.", autor: "EduNasc",
    falas: [],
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
    if (!Object.keys(base).length) return extra && typeof extra === "object" && !Array.isArray(extra) ? clonar(extra) : {};   // mapa livre
    const r = {};
    for (const k of Object.keys(base)) r[k] = extra && k in extra ? mesclar(base[k], extra[k]) : clonar(base[k]);
    return r;
  }
  return extra === undefined || typeof extra !== typeof base ? base : extra;
}

function limparCfg(c) {                                 // números de verdade no layout, venha de onde vier
  const num = (v, a, b) => Math.min(b, Math.max(a, Number(v) || 0));
  const L = {};
  for (const [k, q] of Object.entries(c.layout.livre)) if (k in ITENS && q && typeof q === "object") L[k] = { x: num(q.x, -110, 110), y: num(q.y, -110, 110), l: num(q.l, 3, 120), a: num(q.a, 2, 120) };
  c.layout.livre = L;
  for (const [k, f] of Object.entries(c.layout.fechou)) if (!f || !Array.isArray(f.quais) || !(Number.isFinite(f.dx) || Number.isFinite(f.dy))) delete c.layout.fechou[k];
  const a = c.modulos.atalhos, par = (p) => Array.isArray(p) && p.length === 2;
  a.posicoes = a.posicoes.filter(par).map((p) => p.map((n) => num(n, 0, 100)));
  a.ligacoes = a.ligacoes.filter(par).map((p) => p.map((n) => Math.floor(num(n, 0, 99))));
  for (const k of ["frases", "falas"]) c.textos[k] = c.textos[k].filter((x) => typeof x === "string");
  c.itens.ordem = c.itens.ordem.filter((k) => k in ITENS && !SOLTOS.includes(k));
  c.itens.ordem.push(...Object.keys(ITENS).filter((k) => !SOLTOS.includes(k) && !c.itens.ordem.includes(k)));   // completa com itens novos
  return c;
}

let opcoes = mesclar({ temaProprio: true }, ler("opcoes", {}));
let meus = ler("meus-estilos", {}), guardados = ler("estilos", {}), ativo = ler("estilo", null);
let cfg;
if (ativo && estiloDe(ativo)) cfg = limparCfg(mesclar(PADRAO, ler("config", {})));
else if (ler("config", null) || !ESTILOS.elegante) {     // quem já usava a página continua com ela, como o estilo "Meu"
  cfg = limparCfg(mesclar(PADRAO, ler("config", {})));
  if (!ler("meu-original", null)) gravar("meu-original", cfg);
  ativo = "meu"; gravar("estilo", ativo);
} else {                                                 // página nova: um perfil do Zen pode pedir o estilo em que ela nasce
  const pedido = decodeURIComponent((/^#estilo=([\w%-]+)$/.exec(location.hash) || [])[1] || "");
  ativo = ESTILOS[pedido] && !ESTILOS[pedido].falta ? pedido : "elegante";
  cfg = original(ativo); gravar("estilo", ativo); gravar("config", cfg);
}
if (location.hash.startsWith("#estilo=")) history.replaceState(null, "", location.pathname);
let atalhos = ler("atalhos", null) || clonar(ATALHOS_PADRAO);
let tarefas = ler("tarefas", []);
let imagens = ler("imagens", {});                      // { fundo, avatar, paleta } escolhidos na página

// O app mudou fundo/avatar depois da última visita: o que ele escolheu passa a valer.
(function sincronizarComApp() {
  const vistos = ler("app-vistos", {});
  const ev = APP.eventos || {};
  if (ev.fundo && ev.fundo !== vistos.fundo) { delete imagens.fundo; delete imagens.paleta; vistos.fundo = ev.fundo; if (APP.fundo) cfg.fundo.tipo = "imagem"; }
  if (ev.avatar && ev.avatar !== vistos.avatar) {
    if (APP.avatarFonte) cfg.avatar.fonte = APP.avatarFonte;
    delete imagens.avatar; vistos.avatar = ev.avatar;
  }
  gravar("app-vistos", vistos); gravar("imagens", imagens); gravar("config", cfg);
})();

// Cada gravação guarda a versão anterior: é o que o Desfazer usa.
let ultimo = JSON.stringify(cfg), pilha = [];
const podeDesfazer = () => pilha.length > 0;
const esquecerDesfazer = () => { pilha = []; ultimo = JSON.stringify(cfg); };
const salvar = () => {
  if (previa) return;
  const agora = JSON.stringify(cfg);
  if (agora !== ultimo) { pilha.push(ultimo); if (pilha.length > 60) pilha.shift(); ultimo = agora; }
  gravar("config", cfg);
  $("#desfazer").disabled = !podeDesfazer();
};
function desfazer() {
  if (salvarTimer) { clearTimeout(salvarTimer); salvarTimer = 0; salvar(); }
  if (!pilha.length) return;
  ultimo = pilha.pop(); cfg = JSON.parse(ultimo); gravar("config", cfg);
  tudo(); if (editando) desenharEditor();
}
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
const paletaAtual = () => { const t = cfg.fundo.tipo; return t === "ceu" ? null : t === "papel" ? PAPEL.paleta || null : (imagens.fundo ? imagens.paleta : APP.paleta) || null; };
// As cores do estilo: a paleta dele (se ele tem uma e a opção está ligada) ou o tema do Sidera.
function paletaDe(id) {
  const e = estiloDe(id), p = { ...TEMA_PADRAO, ...(TEMA || {}), ...(opcoes.temaProprio && e && e.paleta || {}) }, base = hex2rgb(p.base);
  const puxar = (cor, minimo) => { let c = hex2rgb(cor); const t = hex2rgb(p.texto); for (let i = 0; i < 12 && contraste(c, base) < minimo; i++) c = c.map((v, j) => v + (t[j] - v) * .15); return rgb2hex(...c); };
  return { ...p, suave: puxar(p.suave, 5.5), acento: puxar(p.primaria, 4.5), sobre: contraste(hex2rgb(p.primaria), base) > 4 ? p.base : p.texto };
}

function corDestaque() {
  const p = paletaAtual();
  switch (cfg.cor.modo) {
    case "tema": return paletaDe(ativo).primaria;
    case "rosa": return ROSA;
    case "imagem": return p && p.cores && p.cores.length ? p.cores[Math.min(cfg.cor.indiceImagem, p.cores.length - 1)] : AZUL;
    case "personalizada": return cfg.cor.personalizada;
    default: return AZUL;
  }
}

// ------------------------------------------------------------------ aplicar aparência
const raiz = document.documentElement.style;
function fundoAtual() { const t = cfg.fundo.tipo; if (t !== "imagem") return t === "papel" ? PAPEL.src || "" : ""; return imagens.fundo || APP.fundo || ""; }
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
  function ceu(W, H, p, f) {                           // o céu do Sidera nas cores do tema: estrelas fixas e o planeta
    const mix = (a, b, q) => { const x = hex2rgb(a), y = hex2rgb(b); return `rgb(${x.map((v, i) => Math.round(v + (y[i] - v) * q)).join()})`; };
    if (f.liso) { ctx.fillStyle = f.fundura ? mix(p.base, "#000000", .3) : mix(p.base, p.primaria, .08); ctx.fillRect(0, 0, W, H); return; }
    let g = ctx.createRadialGradient(W * .5, H * .6, 0, W * .5, H * .6, Math.hypot(W, H) * .62);
    g.addColorStop(0, mix(p.base, p.primaria, .2)); g.addColorStop(.55, mix(p.base, p.primaria, .09)); g.addColorStop(1, mix(p.base, p.primaria, .03));
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    let s = 7; const acaso = () => (s = s * 16807 % 2147483647) / 2147483647;     // sempre o mesmo céu
    ctx.fillStyle = p.texto;
    for (let i = 0; i < 130; i++) { ctx.globalAlpha = .18 + acaso() * .5; ctx.beginPath(); ctx.arc(acaso() * W, acaso() * H, .5 + acaso() * .9, 0, 7); ctx.fill(); }
    ctx.globalAlpha = 1;
    const q = f.planeta;
    if (!q.r) return;
    const r = q.r / 100 * W, x = q.x / 100 * W, y = q.y / 100 * H + r;
    ctx.save(); ctx.shadowColor = p.planeta || p.primaria; ctx.shadowBlur = 60;
    g = ctx.createRadialGradient(x, y - r * .7, 0, x, y - r * .5, r * 1.1);
    g.addColorStop(0, mix(p.base, p.planeta || p.primaria, .7)); g.addColorStop(1, mix(p.base, p.planeta || p.primaria, .5));
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill(); ctx.restore();
  }
  function desenhar() {
    const W = innerWidth, H = innerHeight, dpr = Math.min(devicePixelRatio || 1, 2);
    const blur = img ? cfg.fundo.desfoque : 0;
    const chave = [src, blur, cfg.fundo.ajuste, W, H, dpr, !!img, cfg.visual, cfg.fundo.tipo, JSON.stringify([cfg.fundo.planeta, cfg.fundo.liso, cfg.fundo.fundura, paletaDe(ativo)])].join("|");
    if (chave === ultimo) return;
    ultimo = chave;
    const k = blur >= 3 ? 0.5 : 1;                    // desfocado, meia resolução fica igual e custa 1/4
    c.width = Math.round(W * dpr * k); c.height = Math.round(H * dpr * k);
    ctx.setTransform(dpr * k, 0, 0, dpr * k, 0, 0);
    ctx.filter = "none";
    if (!img && (cfg.visual === "sidera" || cfg.fundo.tipo === "ceu")) { ceu(W, H, paletaDe(ativo), cfg.fundo); return; }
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
  const sidera = cfg.visual === "sidera", pal = paletaDe(ativo);
  document.body.classList.toggle("sidera", sidera);
  document.body.classList.toggle("livre", cfg.layout.modo === "livre");
  for (const k of Object.keys(TEMA_PADRAO).concat("acento", "sobre")) raiz.setProperty("--" + k, pal[k]);
  aplicarMovimento();
  document.body.classList.toggle("minimalista", !sidera && cfg.estilo === "minimalista");
  document.body.classList.toggle("fosco", cfg.vidro.fosco && cfg.estilo !== "minimalista");
  raiz.setProperty("--escurecer", src ? Math.max(cfg.fundo.escurecer, sidera ? 25 : 0) / 100 : 0);
  // proteção extra atrás do texto se a imagem for clara (o texto continua legível com qualquer fundo)
  const p = paletaAtual(), l = src && p && typeof p.luminancia === "number" ? p.luminancia : 0;
  raiz.setProperty("--protecao", Math.max(0, Math.min(0.6, (l - 0.25) * 1.4)).toFixed(2));

  const cor = corDestaque(), texto = legivel(cor), [r, g, b] = hex2rgb(cor);
  raiz.setProperty("--destaque", cor);
  raiz.setProperty("--destaque-texto", texto);
  if (sidera) raiz.setProperty("--destaque-texto", cfg.cor.modo === "tema" ? pal.acento : texto);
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
  raiz.setProperty("--altura-a", cfg.layout.altura + "fr");
  raiz.setProperty("--altura-b", 100 - cfg.layout.altura + "fr");
  raiz.setProperty("--avatar", cfg.avatar.tamanho + "px");
  raiz.setProperty("--fonte", (FONTES[cfg.textos.fonte] || FONTES.outfit)[1]);

  document.querySelectorAll("#cores-rapidas button").forEach((b) => b.classList.toggle("ativo", b.dataset.cor === cfg.cor.modo));
  $("#cores-rapidas").style.display = cfg.itens.botoesCor && !sidera ? "" : "none";
  estrelas.ligar(cfg.fundo.estrelas);

  const av = $("#avatar"), asrc = avatarAtual();
  av.onerror = () => { av.hidden = true; };
  av.hidden = !asrc;
  if (asrc && av.getAttribute("src") !== asrc) av.src = asrc;
  av.classList.toggle("borda", cfg.avatar.borda);
}

// Movimento leve: só estrelas ligadas e órbita. Para na bateria (o Noctalia avisa por dados/energia.js) e com menos animação.
const menosMovimento = matchMedia("(prefers-reduced-motion: reduce)");
const temMovimento = () => cfg.movimento && cfg.itens.visiveis.atalhos && ["estrelas", "orbita"].includes(cfg.modulos.atalhos.visual) && cfg.layout.modo === "livre";
function aplicarMovimento() { document.body.classList.toggle("movimento", temMovimento() && !ENERGIA.bateria && !menosMovimento.matches && !editando); }
menosMovimento.addEventListener("change", aplicarMovimento);

function aplicarLayout() {
  if (cfg.layout.modo === "livre") { aplicarLivre(); return; }
  limparLivre();
  SOLTOS.forEach((k) => { secao(k).hidden = true; });
  const palco = $("#palco"), central = $("#central"), lateral = $("#lateral");
  palco.className = cfg.layout.alinhamento === "centro" ? "" : cfg.layout.alinhamento;
  if (cfg.layout.painel !== "centro") palco.classList.add("lateral-" + cfg.layout.painel);
  // tira os "pares" antigos e recoloca cada bloco na ordem
  central.querySelectorAll(".par").forEach((p) => { p.replaceWith(...p.children); });
  const blocos = Object.fromEntries([...document.querySelectorAll("[data-item]")].filter((b) => !SOLTOS.includes(b.dataset.item)).map((b) => [b.dataset.item, b]));
  const noLado = (k) => cfg.layout.painel !== "centro" && (k === "tarefas" || k === "notas");
  const ordem = cfg.itens.ordem;
  for (let i = 0; i < ordem.length; i++) {
    const k = ordem[i], b = blocos[k];
    b.hidden = !cfg.itens.visiveis[k];
    if (noLado(k)) { lateral.append(b); continue; }
    const prox = ordem[i + 1];
    if ((k === "tarefas" || k === "notas") && (prox === "tarefas" || prox === "notas") && prox !== k
        && cfg.itens.visiveis[k] && cfg.itens.visiveis[prox]) {
      blocos[prox].hidden = false;
      central.append(el("div", { class: "par" }, b, blocos[prox])); i++; continue;
    }
    central.append(b);
  }
  if (editando) molduras();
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

  saudacaoLivre(d);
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
  ajustarTextos("relogio", "saudacao");
}
function textoSaudacao(d = new Date()) {
  const nome = nomeUsuario(), modelo = cfg.textos.saudacoes[periodo(d.getHours())] || "";
  return (nome ? modelo : modelo.replace(/,?\s*\{nome\}/g, "")).replaceAll("{nome}", nome);
}
const usuario = () => (nomeUsuario().split(/\s+/)[0] || "voce").normalize("NFD").replace(/[^\w]/g, "").toLowerCase() + "@sidera";
function comando(p, texto) { p.textContent = ""; p.append(el("b", {}, usuario()), " ~ ", el("i", {}, "❯"), " " + texto); }
function saudacaoLivre(d) {                              // nos estilos novos a saudação é uma linha só
  const f = cfg.layout.modo === "livre" ? cfg.modulos.saudacao.formato : "blocos", p = $("#texto-saudacao");
  const blocos = f === "blocos" || !["linha", "data", "datahora", "dia", "terminal"].includes(f);
  p.hidden = blocos; $("#b-saudacao").classList.toggle("linha-unica", !blocos);
  if (blocos) return;
  const fmt = (o) => new Intl.DateTimeFormat("pt-BR", o).format(d), dia = { day: "numeric", month: "long" }, longa = fmt({ weekday: "long", ...dia });
  const Longa = longa[0].toUpperCase() + longa.slice(1), hora = fmt({ hour: "2-digit", minute: "2-digit", hour12: !cfg.textos.formato24 });
  if (f === "terminal") { comando(p, "hoje"); p.append("\n" + longa + ", " + hora); }
  else p.textContent = f === "linha" ? [textoSaudacao(d), Longa].filter(Boolean).join(". ") : f === "data" ? Longa : f === "dia" ? fmt(dia) : `${Longa}, ${hora}`;
}
let fraseSorteio = Math.random();
function mostrarFrase() {
  const m = cfg.modulos.frase, p = $("#frase"), lista = cfg.textos.frases.filter((f) => f.trim()), c = cfg.textos.citacao.trim();
  p.textContent = "";
  if (m.fonte === "citacao" && c && cfg.layout.modo === "livre") {
    if (m.grande) { p.append(c); if (cfg.textos.autor) p.append(el("small", {}, cfg.textos.autor)); }
    else p.append(`“${c.match(/^.*?[.!?…](?=\s|$)/)?.[0] || c}”` + (cfg.textos.autor ? " — " + cfg.textos.autor : ""));
  } else p.append(lista.length ? lista[Math.floor(fraseSorteio * lista.length)] : "");
  ajustarTextos("frase");
}
function sortearFrase() { fraseSorteio = Math.random(); mostrarFrase(); }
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
  // no estilo Terminal, uma letra sozinha abre o site dela (é só busca: nunca executa comandos)
  const letra = cfg.modulos.atalhos.visual === "lista" && cfg.itens.visiveis.atalhos && letrasDosSites()[q.toLowerCase()];
  if (letra) { abrirSite(letra); return; }
  // parece endereço (sem espaço, com ponto): vai direto
  if (/^(https?:\/\/)?[^\s/]+\.[a-z]{2,}(\/\S*)?$/i.test(q)) {
    location.href = /^https?:\/\//i.test(q) ? q : "https://" + q;
    return;
  }
  location.href = buscadorAtual()[1].replace("%s", encodeURIComponent(q));
});
function atualizarBusca() {
  $("#busca-nome").textContent = buscadorAtual()[0];
  const term = cfg.layout.modo === "livre" && cfg.modulos.busca.visual === "terminal";
  $("#busca-texto").placeholder = term ? "" : cfg.visual === "sidera" ? "Pesquisar ou digitar um endereço" : "Buscar com " + buscadorAtual()[0];
  comando($("#b-busca .comando"), "abrir ou pesquisar");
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
// letra de cada site no estilo Terminal: a primeira do nome que ainda estiver livre
function letrasDosSites() {
  const r = {};
  for (const a of atalhosVisiveis()) {
    const l = [...(a.nome.normalize("NFD").toLowerCase() + "abcdefghijklmnopqrstuvwxyz0123456789")].find((c) => /[a-z0-9]/.test(c) && !r[c]);
    if (l) r[l] = a;
  }
  return r;
}
const abrirSite = (a) => { if (cfg.busca.novaAba) open(a.url, "_blank", "noopener"); else location.href = a.url; };
const atalhosVisiveis = () => cfg.layout.modo === "livre" && cfg.modulos.atalhos.max ? atalhos.slice(0, cfg.modulos.atalhos.max) : atalhos;
addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.altKey || e.metaKey || editando || previa || cfg.layout.modo !== "livre" || cfg.modulos.atalhos.visual !== "lista" || !cfg.itens.visiveis.atalhos) return;
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName) || document.querySelector("dialog[open], #config.aberto, body.galeria-aberta")) return;
  const a = letrasDosSites()[e.key.toLowerCase()];
  if (a) { e.preventDefault(); abrirSite(a); }
});
function iconeAtalho(a) {
  if (TRACOS[a.icone] || (cfg.layout.modo === "livre" && cfg.modulos.atalhos.icones === "traco")) return el("span", { class: "icone" }, traco(tracoDoSite(a)));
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
  const g = $("#atalhos"), livre = cfg.layout.modo === "livre", m = cfg.modulos.atalhos, estr = document.body.classList.contains("estreito");
  // estreita, órbita e constelação viram uma grade comum: nada se sobrepõe
  const visual = !livre ? "cartoes" : estr && ["estrelas", "orbita"].includes(m.visual) ? "cartoes" : m.visual;
  const sec = $("#b-atalhos"), lista = livre && atalhosVisiveis(), letra = visual === "lista" ? Object.fromEntries(Object.entries(letrasDosSites()).map(([l, a]) => [atalhos.indexOf(a), l])) : {};
  sec.className = livre ? "v-" + visual : "";
  if (visual === "lista") comando($("#atalhos-titulo"), "sites"); else $("#atalhos-titulo").textContent = livre ? m.titulo : "";
  g.textContent = "";
  (lista || atalhos).forEach((a, i) => {
    const item = el("a", {
      class: "atalho vidro", href: a.url, draggable: true, title: a.url,
      target: cfg.busca.novaAba ? "_blank" : "_self", rel: "noopener noreferrer",
    }, visual === "lista" ? el("b", { class: "letra" }, letra[i] || "·") : iconeAtalho(a), el("span", { class: "nome" }, a.nome),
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
  if (livre && !m.max && (visual === "cartoes" || visual === "painel"))
    g.append(el("button", { class: "atalho vidro mais", onclick: () => editarAtalho(-1) }, el("span", { class: "icone" }, traco("mais")), el("span", { class: "nome" }, "Adicionar")));
  const n = g.children.length, linhas = visual === "painel" ? (n > 10 ? 3 : n > 4 ? 2 : 1) : n > 8 ? Math.ceil(n / 8) : 1;
  g.style.setProperty("--colunas", Math.max(1, visual === "lista" ? (n <= 10 ? 2 : n <= 15 ? 3 : 4) : Math.ceil(n / linhas)));
  if (visual === "estrelas") ligarEstrelas();
  if (visual === "orbita") porEmOrbita();
  if (editando) molduras();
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
function abrirConfig() { terminarPrevia(); document.body.classList.add("config-aberta"); painel.classList.add("aberto"); $("#veu").classList.add("aberto"); painel.setAttribute("aria-hidden", "false"); $("#estilo-nome").textContent = nomeEstilo(ativo); desenharAba(); }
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
  if (!confirm(`Restaurar o padrão do estilo “${nomeEstilo(ativo)}”?\nOs outros estilos, seus textos, atalhos, tarefas e notas ficam como estão.`)) return;
  restaurarEstilo(); desenharAba();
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
    if (p.has("frase")) sortearFrase(); else if (p.has("frase-atual") || p.has("relogio")) mostrarFrase();
    if (p.has("vesper")) { desenharVesper(); desenharFala(); }
    if (p.has("layout")) ajustarTextos();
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
      escolha("Aparência", cfg.visual === "sidera" ? "sidera" : cfg.estilo, [["sidera", "Sidera (cores do tema)"], ["elegante", "Cartões de vidro"], ["minimalista", "Sem cartões"]],
        (v) => { if (v === "sidera") { cfg.visual = v; cfg.cor.modo = "tema"; } else { cfg.visual = "cartoes"; cfg.estilo = v; } setTimeout(desenharAba); }, "deste estilo", [...PADRAO_PARTES, "atalhos"]),
      grupo("Fundo"),
      escolha("Mostrar", cfg.fundo.tipo, [["ceu", "Céu do Sidera"], ["papel", "Papel de parede atual"], ["imagem", "Imagem minha"]],
        (v) => { cfg.fundo.tipo = v; setTimeout(desenharAba); }, cfg.fundo.tipo === "papel" && !PAPEL.src ? "ainda não recebi o papel de parede: troque o papel uma vez ou abra o app Sidera" : ""),
      ...(cfg.fundo.tipo === "ceu" ? [
        deslizar("Tamanho do planeta", cfg.fundo.planeta.r, 0, 80, 1, " %", (v) => cfg.fundo.planeta.r = v),
        deslizar("Altura do planeta", 100 - cfg.fundo.planeta.y, 0, 90, 1, " %", (v) => cfg.fundo.planeta.y = 100 - v),
        deslizar("Posição do planeta", cfg.fundo.planeta.x, 0, 100, 1, " %", (v) => cfg.fundo.planeta.x = v),
        chave("Céu liso", cfg.fundo.liso, (v) => cfg.fundo.liso = v, "sem estrelas nem planeta"),
      ] : []),
      ...(cfg.fundo.tipo !== "imagem" ? [] : [previa,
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
          APP.fundo ? "Voltar à do app" : "Tirar imagem") : null)]),
      cfg.fundo.tipo === "ceu" ? null : escolha("Ajuste", cfg.fundo.ajuste, [["preencher", "Preencher"], ["ajustar", "Ajustar"], ["centralizar", "Centralizar"]], (v) => cfg.fundo.ajuste = v),
      cfg.fundo.tipo === "ceu" ? null : deslizar("Desfoque", cfg.fundo.desfoque, 0, 30, 1, " px", (v) => cfg.fundo.desfoque = v),
      cfg.fundo.tipo === "ceu" ? null : deslizar("Escurecimento", cfg.fundo.escurecer, 0, 90, 1, " %", (v) => cfg.fundo.escurecer = v),
      chave("Estrelas animadas", cfg.fundo.estrelas, (v) => cfg.fundo.estrelas = v, "por cima da imagem"),
      grupo("Cor de destaque"),
      escolha("Modo", cfg.cor.modo, [["tema", "Tema do Sidera"], ["azul", "Azul"], ["rosa", "Rosa"], ["imagem", "Da imagem"], ["personalizada", "Personalizada"]],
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
    const livre = cfg.layout.modo === "livre";
    if (livre) return modulosLivres();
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
      el("p", { class: "nota" }, "Este estilo é uma coluna. Em “Editar página” dá para pôr cada módulo onde quiser" + (SEM_ELA ? "." : ", inclusive a Vésper.")),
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
  vesper() {
    const v = cfg.modulos.vesper, ligar = (k) => (x) => { mostrarModulo(k, x); setTimeout(desenharAba); }, P = ["aparencia", "layout", "relogio", "atalhos", "vesper"];
    if (!VESPER.poses.length) return [el("p", { class: "nota" }, "A arte da Vésper não está instalada neste computador. Instale o pacote sidera-arte-vesper e abra o app Sidera.")];
    const falas = el("textarea", { placeholder: "Uma fala por linha. Vazio: as falas dela.", oninput: (e) => mudou((x) => cfg.textos.falas = x.split("\n").map((y) => y.trim()).filter(Boolean), ["vesper"])(e.target.value) });
    falas.value = cfg.textos.falas.join("\n");
    const poses = el("div", { class: "poses" });
    for (const p of VESPER.poses.filter((p) => v.roupa !== "yandere" ? !/^yandere/.test(p.id) : /^yandere/.test(p.id))) poses.append(el("button", { title: p.nome, "aria-label": p.nome, class: poseDaVez().id === p.id ? "ativo" : "",
      onclick: () => { v.pose = p.id; salvar(); aplicar(["vesper"]); desenharAba(); } }, el("img", { src: "dados/vesper/" + p.arquivo, alt: "", loading: "lazy" }), el("small", {}, p.nome)));
    const linha = (t, val, ops, fn) => escolha(t, val, ops, (x) => { fn(x); setTimeout(desenharAba); }, "", P);
    return [
      grupo("Vésper na página"),
      el("label", { class: "linha" }, rotulo("Mostrar"), el("input", { type: "checkbox", class: "chave", checked: cfg.itens.visiveis.vesper, onchange: (e) => mudou(ligar("vesper"), P)(e.target.checked) })),
      linha("Roupa", v.roupa, [["padrao", "Padrão"], ["yandere", "Yandere"], ["data", "Pela data"]], (x) => v.roupa = x),
      linha("Enquadrar", v.corte, [["busto", "De perto"], ["inteira", "Figura inteira"]], (x) => v.corte = x),
      el("p", { class: "nota" }, "“Pela data” veste Natal, Ano-Novo e festa junina nos dias certos. Tamanho e posição: “Editar página”."),
      grupo("Pose"), poses,
      grupo("Falas"),
      el("label", { class: "linha" }, rotulo("Falar em balão"), el("input", { type: "checkbox", class: "chave", checked: cfg.itens.visiveis.fala, onchange: (e) => mudou(ligar("fala"), P)(e.target.checked) })),
      linha("Formato", cfg.modulos.fala.visual, [["balao", "Balão"], ["caixa", "Caixa de diálogo"], ["texto", "Só o texto"]], (x) => cfg.modulos.fala.visual = x),
      el("div", { class: "linha bloco" }, rotulo("Falas minhas", "{nome} e {periodo} são trocados"), falas),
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
      grupo("Citação (estilos Elegante, Completo e Diário)"),
      texto("Texto", cfg.textos.citacao, (v) => cfg.textos.citacao = v),
      texto("Autor", cfg.textos.autor, (v) => cfg.textos.autor = v),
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
// opções próprias de cada módulo ligado, no layout livre
function modulosLivres() {
  const M = cfg.modulos, v = cfg.itens.visiveis, P = [...PADRAO_PARTES, "atalhos", "frase-atual", "vesper"], op = (t, val, ops, fn, sub) => escolha(t, val, ops, fn, sub, P);
  const mudaP = (fn) => (e) => mudou(fn, P)(e.target.checked), ch = (t, val, fn, sub) => el("label", { class: "linha" }, rotulo(t, sub), el("input", { type: "checkbox", class: "chave", checked: val, onchange: mudaP(fn) }));
  const lados = [["esquerda", "Esquerda"], ["centro", "Centro"], ["direita", "Direita"]];
  const r = [el("div", { class: "botoes", style: "justify-content:flex-start" }, el("button", { onclick: () => editar(true) }, "Editar na página: mover e redimensionar")), grupo("Módulos")];
  for (const k of Object.keys(ITENS)) r.push(ch(ITENS[k], v[k], (x) => { mostrarModulo(k, x); setTimeout(desenharAba); }));
  if (v.relogio) r.push(grupo("Relógio"), op("Alinhar", M.relogio.alinhar, lados, (x) => M.relogio.alinhar = x), ch("Dentro de um planeta", M.relogio.planeta, (x) => M.relogio.planeta = x));
  if (v.saudacao) r.push(grupo("Saudação"), op("Mostrar", M.saudacao.formato, [["linha", "Saudação e data"], ["data", "Data"], ["datahora", "Data e hora"], ["dia", "Dia e mês"], ["blocos", "Avatar, saudação e data"], ["terminal", "Terminal"]], (x) => M.saudacao.formato = x), op("Alinhar", M.saudacao.alinhar, lados, (x) => M.saudacao.alinhar = x));
  if (v.busca) r.push(grupo("Busca"), op("Formato", M.busca.visual, [["barra", "Barra"], ["terminal", "Terminal"]], (x) => M.busca.visual = x));
  if (v.atalhos) r.push(grupo("Atalhos"), op("Formato", M.atalhos.visual, [["cartoes", "Cartões"], ["icones", "Só ícones"], ["painel", "Painel"], ["escolhas", "Escolhas"], ["lista", "Lista com letras"], ["estrelas", "Constelação"], ["orbita", "Órbita"]], (x) => M.atalhos.visual = x),
    op("Ícones", M.atalhos.icones, [["traco", "Desenhados"], ["site", "Do site ou letras"]], (x) => M.atalhos.icones = x),
    deslizar("Quantos (0 = todos)", M.atalhos.max, 0, 16, 1, "", (x) => { M.atalhos.max = x; aplicar(["atalhos"]); }), texto("Título", M.atalhos.titulo, (x) => { M.atalhos.titulo = x; aplicar(["atalhos"]); }));
  if (v.notas) r.push(grupo("Notas"), texto("Título", M.notas.titulo, (x) => M.notas.titulo = x), ch("Sem cartão", M.notas.solto, (x) => M.notas.solto = x));
  if (v.tarefas) r.push(grupo("Tarefas"), ch("Sem cartão", M.tarefas.solto, (x) => M.tarefas.solto = x));
  if (v.frase) r.push(grupo("Frase"), op("Mostrar", M.frase.fonte, [["citacao", "A citação"], ["lista", "Sorteada da lista"]], (x) => M.frase.fonte = x), ch("Grande", M.frase.grande, (x) => M.frase.grande = x));
  r.push(grupo("Geral"), deslizar("Escala geral", cfg.layout.escala, 60, 160, 5, " %", (x) => cfg.layout.escala = x));
  if (["estrelas", "orbita"].includes(M.atalhos.visual)) r.push(ch("Movimento leve", cfg.movimento, (x) => cfg.movimento = x, "para sozinho na bateria e com menos animação"));
  return r;
}
$("#estilo-trocar").onclick = abrirGaleria;
$("#estilo-editar").onclick = () => editar(true);
if (!ARMAZENA) $("#sem-armazenamento").hidden = false;
function desenharAba() {
  const rolagem = corpo.scrollTop;
  corpo.textContent = "";
  corpo.append(...ABAS[abaAtual]().filter(Boolean));
  corpo.scrollTop = rolagem;
}

// ------------------------------------------------------------------ backup
function exportar() {
  baixar({ sidera_nova_aba: 1, exportado: new Date().toISOString(), config: cfg, estilo: ativo, estilos: guardados, meus, opcoes,
    meuOriginal: ler("meu-original", null), atalhos, tarefas, notas: notas.value, imagens }, `sidera-nova-aba-${new Date().toISOString().slice(0, 10)}.json`);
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
      if (d.sidera_estilo === 1) { receberEstilo(d); return; }
      if (d.sidera_nova_aba !== 1) throw new Error("não é um backup da página do Sidera");
      const obj = (o) => o && typeof o === "object" && !Array.isArray(o) ? o : {};
      meus = Object.fromEntries(Object.entries(obj(d.meus)).filter(([k, e]) => /^meu-\w+$/.test(k) && e && e.config).map(([k, e]) => [k, { nome: String(e.nome || "Meu").slice(0, 40), resumo: "Estilo meu", config: obj(e.config), ...(e.paleta && Object.values(e.paleta).every(corValida) ? { paleta: e.paleta } : {}) }]));
      guardados = Object.fromEntries(Object.entries(obj(d.estilos)).filter(([k]) => ESTILOS[k] || meus[k]));
      opcoes = mesclar({ temaProprio: true }, obj(d.opcoes));
      ativo = d.estilo && estiloDe(d.estilo) ? d.estilo : "meu";                 // backup antigo não tinha estilos: é o "Meu"
      cfg = limparCfg(mesclar(PADRAO, d.config || {}));
      gravar("meu-original", obj(d.meuOriginal).itens ? d.meuOriginal : d.estilo ? null : cfg);
      gravar("meus-estilos", meus); gravar("estilos", guardados); gravar("opcoes", opcoes); gravar("estilo", ativo); esquecerDesfazer();
      if (Array.isArray(d.atalhos)) atalhos = d.atalhos.filter((a) => a && urlSegura(a.url)).map((a) => ({ nome: String(a.nome || "").slice(0, 40), url: urlSegura(a.url), icone: a.icone === "letras" || TRACOS[a.icone] ? a.icone : "favicon" }));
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
function tudo() { aplicarAparencia(); aplicarLayout(); desenharVesper(); desenharFala(); iniciarRelogio(); atualizarBusca(); desenharAtalhos(); mostrarFrase(); ajustarTextos(); }
{ const s = $("#dlg-atalho select"); Object.entries(NOMES_TRACO).forEach(([k, n]) => s.append(el("option", { value: k }, "Desenho: " + n))); }
tudo();
desenharTarefas();
document.fonts.ready.then(() => ajustarTextos());        // a Outfit chega depois e muda a largura dos textos
// O tema, o papel de parede e a energia mudam fora da página: ao voltar para a aba, lê de novo.
function recarregarDados() {
  const antes = JSON.stringify([window.SIDERA_TEMA, window.SIDERA_PAPEL, window.SIDERA_ENERGIA]);
  Promise.all(["tema", "papel", "energia"].map((n) => new Promise((ok) => {
    const s = el("script", { src: `dados/${n}.js?${Date.now()}` }); s.onload = s.onerror = () => { s.remove(); ok(); }; document.head.append(s);
  }))).then(() => {
    if (JSON.stringify([window.SIDERA_TEMA, window.SIDERA_PAPEL, window.SIDERA_ENERGIA]) === antes) return;
    TEMA = window.SIDERA_TEMA || null; PAPEL = window.SIDERA_PAPEL || {}; ENERGIA = window.SIDERA_ENERGIA || {};
    aplicarAparencia();
  });
}
document.addEventListener("visibilitychange", () => { if (!document.hidden) recarregarDados(); });
addEventListener("focus", recarregarDados);
setInterval(() => { if (!document.hidden && temMovimento()) recarregarDados(); }, 30000);
// #config abre o ⚙; #config-layout, #config-textos, #config-busca abrem direto numa aba
function pelaHash() {
  const m = location.hash.match(/^#config(?:-(fundo|layout|vesper|textos|busca))?$/);
  if (m && m[1] === "vesper" && SEM_ELA) m[1] = "layout";
  if (location.hash === "#editar") editar(true);
  if (location.hash === "#estilos") abrirGaleria();
  const usar = location.hash.match(/^#usar=([\w-]+)$/);      // o app Sidera troca o estilo por aqui
  if (usar) {
    history.replaceState(null, "", location.pathname);
    if (estiloDe(usar[1]) && !estiloDe(usar[1]).falta) { trocarEstilo(usar[1]); aviso(`Estilo “${nomeEstilo(ativo)}” em uso`); }
  }
  if (!m) return;
  if (m[1]) { abaAtual = m[1]; document.querySelectorAll("#config nav button").forEach((x) => x.setAttribute("aria-selected", x.dataset.aba === abaAtual)); }
  abrirConfig();
}
pelaHash();
addEventListener("hashchange", pelaHash);
// Outra aba mudou algo: acompanha.
addEventListener("storage", (e) => {
  if (!e.key || !e.key.startsWith(CHAVE)) return;
  terminarPrevia(false);
  meus = ler("meus-estilos", {}); guardados = ler("estilos", {}); opcoes = mesclar({ temaProprio: true }, ler("opcoes", {})); ativo = ler("estilo", ativo);
  cfg = limparCfg(mesclar(PADRAO, ler("config", {}))); esquecerDesfazer(); atalhos = ler("atalhos", atalhos); tarefas = ler("tarefas", []); imagens = ler("imagens", {});
  if (e.key === CHAVE + "notas" && document.activeElement !== notas) notas.value = ler("notas", "");
  tudo(); desenharTarefas();
});
