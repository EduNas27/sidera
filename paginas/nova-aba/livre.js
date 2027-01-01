/* Sidera — módulos em posição livre, edição na própria página e o que cada módulo desenha nos estilos novos.
 * Posições em % da área da página (cfg.layout.livre[modulo] = {x, y, l, a}): o layout acompanha a janela.
 * Janela estreita: tudo vira uma coluna, na ordem de cima para baixo. */
"use strict";

const ESTREITA = 820, BAIXA = 460;
const estreito = () => innerWidth < ESTREITA || innerHeight < BAIXA;
const secao = (k) => document.querySelector(`[data-item="${k}"]`);
const mod = (k) => cfg.modulos[k] || {};
let editando = false;

// ------------------------------------------------------------------ ícones de traço
const TRACOS = {
  email: "M3 6h18v12H3zM3 7l9 7 9-7", codigo: "M8 7l-5 5 5 5M16 7l5 5-5 5", video: "M4 5h16v14H4zM10 9l5 3-5 3z",
  livro: "M6 3h12v18H6zM9 7h6", conversa: "M4 5h16v11H11l-4 4v-4H4z", lapis: "M5 19l1-4L16 5l3 3L9 18z",
  globo: "M12 3a9 9 0 100 18 9 9 0 000-18M3 12h18M12 3c5 5 5 13 0 18M12 3c-5 5-5 13 0 18", documento: "M6 3h8l4 4v14H6zM9 12h6M9 16h6",
  mapa: "M12 21c5-6 7-9 7-12a7 7 0 10-14 0c0 3 2 6 7 12M12 7a2 2 0 100 4 2 2 0 000-4", painel: "M4 4h16v16H4zM10 4v16", mais: "M12 5v14M5 12h14",
  busca: "M10 4a6 6 0 100 12 6 6 0 000-12M15 15l5 5", relogio: "M12 3a9 9 0 100 18 9 9 0 000-18M12 7v5l3 2", lua: "M20 14A8 8 0 1110 4a7 7 0 0010 10z",
  tarefa: "M4 12l5 5L20 6", estrela: "M12 2l2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4z",
};
const NOMES_TRACO = { email: "Envelope", codigo: "Código", video: "Vídeo", livro: "Livro", conversa: "Conversa", lapis: "Lápis", globo: "Globo", documento: "Documento", mapa: "Mapa", painel: "Painel" };
function traco(nome) {
  const NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg"), p = document.createElementNS(NS, "path");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "traco"); s.setAttribute("aria-hidden", "true");
  p.setAttribute("d", TRACOS[nome] || TRACOS.globo); s.append(p);
  return s;
}
function tracoDoSite(a) {
  if (TRACOS[a.icone]) return a.icone;
  let h = ""; try { h = new URL(a.url).hostname; } catch {}
  for (const [re, n] of [[/mail|outlook|proton/, "email"], [/git|codeberg|stackoverflow/, "codigo"], [/youtu|twitch|netflix|vimeo/, "video"],
    [/wiki|book|medium|kindle/, "livro"], [/chat|whats|telegram|discord|slack|claude/, "conversa"], [/maps|openstreetmap/, "mapa"],
    [/news|noticia|g1\.|folha/, "documento"], [/docs|notion|office/, "lapis"]]) if (re.test(h)) return n;
  return "globo";
}

// ------------------------------------------------------------------ texto que cabe na caixa
function caber(caixa, texto, max, min = 8) {
  const L = caixa.clientWidth, A = caixa.clientHeight;
  if (!L || !A) return;
  let a = min, b = max;
  const serve = (t) => { texto.style.fontSize = t + "px"; return texto.scrollWidth <= L + 1 && texto.scrollHeight <= A + 1; };
  if (!serve(b)) { while (b - a > 0.5) { const m = (a + b) / 2; if (serve(m)) a = m; else b = m; } serve(a); }
}
const AJUSTES = { relogio: ["#relogio", 30], saudacao: ["#texto-saudacao", 1.3], frase: ["#frase", 1.2], fala: ["#fala-texto", 1.35] };   // tamanho máximo, em rem
function ajustarTextos(...quais) {
  const livre = cfg.layout.modo === "livre" && !estreito(), rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
  for (const k of quais.length ? quais : Object.keys(AJUSTES)) {
    const [sel, max] = AJUSTES[k], t = document.querySelector(sel), s = secao(k);
    if (!t || !s) continue;
    if (!livre || s.hidden) { t.style.fontSize = ""; continue; }
    caber(k === "fala" ? document.querySelector("#fala-area") : s, t, rem * (k === "frase" && mod("frase").grande ? 7 : k === "saudacao" && mod(k).formato === "terminal" ? 1.1 : max));
  }
}

// ------------------------------------------------------------------ layout
// na coluna estreita: hora e saudação em cima, a Vésper no fim, o resto na ordem da tela
const peso = (k) => k === "vesper" ? 2 : k === "relogio" || k === "saudacao" ? 0 : 1;
function aplicarLivre() {
  const palco = document.querySelector("#livre"), estr = estreito();
  document.body.classList.toggle("estreito", estr);
  const v = cfg.itens.visiveis, ordem = Object.keys(ITENS).filter((k) => v[k] && secao(k));
  const p = (k) => cfg.layout.livre[k] || (cfg.layout.livre[k] = { ...(LUGAR[k] || { x: 30, y: 30, l: 40, a: 20 }) });
  Object.keys(ITENS).forEach((k) => { const s = secao(k); if (s) { s.hidden = !v[k]; palco.append(s); } });
  if (estr) ordem.sort((a, b) => peso(a) - peso(b) || p(a).y - p(b).y || p(a).x - p(b).x);
  ordem.forEach((k, i) => {
    const s = secao(k), c = p(k);
    s.style.cssText = estr ? `order:${i}` : `left:${c.x}%;top:${c.y}%;width:${c.l}%;height:${c.a}%`;
    s.dataset.alinhar = mod(k).alinhar || "esquerda";
    s.classList.toggle("solto", !!mod(k).solto);
  });
  secao("relogio").classList.toggle("planeta", !!mod("relogio").planeta);
  secao("busca").classList.toggle("terminal", mod("busca").visual === "terminal");
  secao("frase").classList.toggle("grande", !!mod("frase").grande);
  document.querySelector("#b-notas h2").textContent = mod("notas").titulo || "Notas";
  if (editando) molduras();
}
function limparLivre() {                                 // volta ao modo coluna
  Object.keys(ITENS).forEach((k) => { const s = secao(k); if (s) { s.style.cssText = ""; s.classList.remove("planeta", "terminal", "grande", "solto"); delete s.dataset.alinhar; } });
  document.body.classList.remove("estreito");
  document.querySelector("#b-notas h2").textContent = "Notas";
}
const LUGAR = {                                          // onde um módulo aparece quando o estilo não diz
  saudacao: { x: 6, y: 5, l: 40, a: 5 }, relogio: { x: 6, y: 12, l: 28, a: 14 }, busca: { x: 6, y: 78, l: 44, a: 8 }, atalhos: { x: 6, y: 62, l: 44, a: 13 },
  tarefas: { x: 6, y: 30, l: 26, a: 34 }, notas: { x: 34, y: 30, l: 26, a: 34 }, frase: { x: 6, y: 91, l: 44, a: 5 }, vesper: { x: 68, y: 30, l: 30, a: 70 },
  fala: { x: 48, y: 14, l: 26, a: 14 }, estrela: { x: 72, y: 8, l: 12, a: 20 },
};
// O estilo em coluna vira livre no lugar exato em que está na tela, na primeira vez que se move algo.
function virarLivre() {
  if (cfg.layout.modo === "livre") return;
  const W = innerWidth, H = innerHeight, r1 = (n) => Math.round(n * 10) / 10, livre = {};
  Object.keys(ITENS).forEach((k) => {
    const s = secao(k), r = s && !s.hidden && s.getBoundingClientRect();
    if (r && r.width) livre[k] = { x: r1(r.left / W * 100), y: r1((r.top + scrollY) / H * 100), l: r1(r.width / W * 100), a: r1(r.height / H * 100) };
  });
  // o que passava da altura da tela encolhe junto, para caber sem rolagem
  const fim = Math.max(...Object.values(livre).map((c) => c.y + c.a), 0);
  if (fim > 98) Object.values(livre).forEach((c) => { c.y = r1(c.y * 98 / fim); c.a = r1(c.a * 98 / fim); });
  cfg.layout.modo = "livre"; cfg.layout.livre = livre;
  if (!cfg.itens.visiveis.saudacao) return;
  cfg.modulos.saudacao.formato = "blocos";
}
// Desligar um módulo puxa para cima os que estavam logo abaixo, e religar devolve o lugar.
function mostrarModulo(k, sim, c = cfg) {
  if (c.itens.visiveis[k] === sim) return;
  if (sim && ["vesper", "fala", "estrela"].includes(k) && c.layout.modo !== "livre") {      // eles só existem no layout livre
    virarLivre();
    if (k === "vesper") {                                // abre espaço à direita
      const L = c.layout.livre, o = Object.values(L), d = Math.max(...o.map((q) => q.x + q.l)), e = Math.min(...o.map((q) => q.x)), dx = Math.min(e - 3, d - 66);
      if (dx > 0) o.forEach((q) => { q.x = Math.round((q.x - dx) * 10) / 10; });
    }
  }
  if (c.layout.modo === "livre") {
    const L = c.layout.livre, q = L[k], fechou = c.layout.fechou;
    if (!sim && q && !["vesper", "estrela", "fala"].includes(k)) {
      const abaixo = Object.keys(L).filter((o) => o !== k && o !== "vesper" && c.itens.visiveis[o] && L[o].y >= q.y + q.a - 0.5 && L[o].x < q.x + q.l && L[o].x + L[o].l > q.x);
      const vizinho = Object.keys(L).some((o) => o !== k && o !== "vesper" && c.itens.visiveis[o] && L[o].y < q.y + q.a && L[o].y + L[o].a > q.y);
      if (abaixo.length && !vizinho) {
        const dy = Math.min(...abaixo.map((o) => L[o].y)) - q.y;
        const perto = abaixo.filter((o) => L[o].y < 85);     // o que está preso ao rodapé continua no rodapé
        perto.forEach((o) => { L[o].y = Math.round((L[o].y - dy) * 10) / 10; });
        fechou[k] = { dy, quais: perto };
      }
    } else if (sim && k !== "vesper" && fechou[k]) {
      fechou[k].quais.forEach((o) => { if (L[o]) L[o].y = Math.round((L[o].y + fechou[k].dy) * 10) / 10; });
      delete fechou[k];
    }
    // sem nada de um dos lados, o conjunto vai para o centro (e volta quando a Vésper volta)
    if (k === "vesper") {
      const outros = Object.keys(L).filter((o) => o !== k && c.itens.visiveis[o]);
      if (!sim && outros.length) {
        const e = Math.min(...outros.map((o) => L[o].x)), d = 100 - Math.max(...outros.map((o) => L[o].x + L[o].l)), dx = Math.round((d - e) * 5) / 10;
        if (Math.abs(dx) > 8 && d - e < 70) { outros.forEach((o) => { L[o].x = Math.round((L[o].x + dx) * 10) / 10; }); fechou[k] = { dx, quais: outros }; }
      }
      else if (fechou[k]) { fechou[k].quais.forEach((o) => { if (L[o]) L[o].x = Math.round((L[o].x - fechou[k].dx) * 10) / 10; }); delete fechou[k]; }
    }
  }
  c.itens.visiveis[k] = sim;
}

// ------------------------------------------------------------------ Vésper e a fala dela
const VESPER = window.SIDERA_VESPER || { poses: [] };
function poseDaVez(c = cfg) {
  const v = c.modulos.vesper, tem = (id) => VESPER.poses.find((p) => p.id === id), d = new Date(), n = (d.getMonth() + 1) * 100 + d.getDate();
  let id = v.pose;
  if (v.roupa !== "yandere" && /^yandere/.test(id)) id = "carinhosa";
  if (v.roupa === "yandere") id = /^yandere/.test(id) ? id : "yandere";
  if (v.roupa === "data") id = n >= 1220 && n <= 1226 ? "data_natal" : n >= 1230 || n <= 102 ? "data_ano_novo" : n >= 612 && n <= 630 ? "data_festa_junina" : id;
  return tem(id) || tem("carinhosa") || VESPER.poses[0];
}
const FALAS = {
  normal: ["Boa {periodo}{nome}. Por onde começamos?", "Guardei o seu lugar no céu. O que vamos ver hoje?", "Sem pressa{nome}. As estrelas também demoram a chegar."],
  yandere: ["Até a noite mais calma tem um lado que ninguém viu.", "Você demorou{nome}. Eu contei cada minuto.", "Fique só mais um pouco. As outras abas podem esperar."],
};
function desenharVesper() {
  const s = secao("vesper"), im = s.querySelector("img"), p = poseDaVez(), v = mod("vesper");
  s.classList.toggle("busto", v.corte === "busto");
  s.classList.toggle("vazia", !p);
  // sem a arte, ou com ela escondida, o CSS mostra a estrela no mesmo lugar: nunca um buraco
  if (p) { const src = "dados/vesper/" + p.arquivo; if (im.getAttribute("src") !== src) im.src = src; im.alt = "Vésper: " + p.nome; }
}
let falaSorteio = Math.random();
function desenharFala() {
  const f = mod("fala"), s = secao("fala"), minhas = cfg.textos.falas.filter((x) => x.trim()), nome = nomeUsuario();
  const lista = minhas.length ? minhas : FALAS[f.tom] || FALAS.normal;
  const per = { madrugada: "madrugada", manha: "manhã", tarde: "tarde", noite: "noite" }[periodo(new Date().getHours())];
  let t = lista[Math.floor(falaSorteio * lista.length)].replace("{nome}", nome ? ", " + nome : "").replace("{periodo}", per);
  if (per === "manhã") t = t.replace("Boa manhã", "Bom dia"); else if (per === "madrugada") t = t.replace("Boa madrugada", "Boa noite");
  document.querySelector("#fala-texto").textContent = t;
  s.dataset.visual = f.visual || "balao";
}

// ------------------------------------------------------------------ atalhos: estrelas e órbita
function ligarEstrelas() {
  const g = document.querySelector("#atalhos"), m = mod("atalhos"), nos = [...g.querySelectorAll(".atalho")];
  let s = g.querySelector("svg.linhas");
  if (!s) { s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("class", "linhas"); g.prepend(s); }
  s.textContent = "";
  const lig = (m.ligacoes || []).filter(([a, b]) => a < nos.length && b < nos.length);
  nos.forEach((_, i) => { if (i && !lig.some((l) => l.includes(i))) lig.push([i - 1, i]); });     // estrela nova entra ligada à anterior
  const pos = (i) => m.posicoes[i] || [10 + i * 37 % 80, 10 + i * 53 % 80];
  nos.forEach((n, i) => { const [x, y] = pos(i); n.style.left = x + "%"; n.style.top = y + "%"; });
  for (const [a, b] of lig) {
    const l = document.createElementNS("http://www.w3.org/2000/svg", "line"), [x1, y1] = pos(a), [x2, y2] = pos(b);
    Object.entries({ x1, y1, x2, y2 }).forEach(([k, v]) => l.setAttribute(k, v + "%")); s.append(l);
  }
}
function porEmOrbita() {
  const g = document.querySelector("#atalhos"), nos = [...g.querySelectorAll(".atalho")], W = g.clientWidth, H = g.clientHeight;
  if (!W || !H) return;
  const rx = Math.max(10, W * .38), ry = Math.max(10, H * .39), n = nos.length;
  g.style.setProperty("--anel", `${rx * 2}px`); g.style.setProperty("--anel-a", `${ry * 2}px`);
  // pontos igualmente espaçados no ângulo; o movimento é do compositor (offset-path), sem JavaScript por quadro
  nos.forEach((no, i) => {
    no.style.offsetPath = `path("M ${W / 2} ${H / 2 - ry} a ${rx} ${ry} 0 1 1 -0.01 0 z")`;
    no.style.setProperty("--parte", i / n * 100 + "%");
    no.style.animationDelay = `${-600 * i / n}s`;
  });
}

// ------------------------------------------------------------------ edição na página
const NOMES_CURTOS = { saudacao: "Saudação", relogio: "Relógio", busca: "Busca", atalhos: "Atalhos", tarefas: "Tarefas", notas: "Notas", frase: "Frase", vesper: "Vésper", fala: "Fala", estrela: "Estrela" };
const ICONE_MOD = { saudacao: "estrela", relogio: "relogio", busca: "busca", atalhos: "mais", tarefas: "tarefa", notas: "documento", frase: "lapis", vesper: "lua", fala: "conversa", estrela: "estrela" };
function molduras() {
  document.querySelectorAll(".moldura").forEach((m) => m.remove());
  if (!editando || estreito()) return;
  Object.keys(ITENS).filter((k) => cfg.itens.visiveis[k]).forEach((k) => {
    const s = secao(k), m = el("div", { class: "moldura", tabindex: 0, "aria-label": `${NOMES_CURTOS[k]}: setas movem, Shift e setas mudam o tamanho` },
      el("span", { class: "etiqueta" }, NOMES_CURTOS[k]), el("span", { class: "canto", title: "Puxe para mudar o tamanho" }));
    s.append(m);
    m.addEventListener("pointerdown", (e) => arrastar(e, k, e.target.classList.contains("canto")));
    m.addEventListener("keydown", (e) => {
      const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (!d) return;
      e.preventDefault(); prepararLivre();
      const c = cfg.layout.livre[k];
      if (e.shiftKey) { c.l = Math.max(4, c.l + d[0]); c.a = Math.max(3, c.a + d[1]); } else { c.x += d[0]; c.y += d[1]; }
      aplicarLivre(); redesenhar(k); salvarLogo(); secao(k).querySelector(".moldura")?.focus();
    });
  });
  if (mod("atalhos").visual === "estrelas") document.querySelectorAll("#atalhos .atalho").forEach((n, i) => {
    const p = el("span", { class: "moldura no", title: "Arraste a estrela" }); n.append(p);
    p.addEventListener("pointerdown", (e) => arrastarEstrela(e, i));
  });
}
function prepararLivre() { if (cfg.layout.modo !== "livre") { virarLivre(); aplicarLayout(); } }
function redesenhar(k) {
  ajustarTextos(...(AJUSTES[k] ? [k] : []));
  if (k === "atalhos" && mod("atalhos").visual === "orbita") porEmOrbita();
}
function mover(e, passo, fim) {
  e.preventDefault(); e.stopPropagation();
  const alvo = e.currentTarget, id = e.pointerId;
  try { alvo.setPointerCapture(id); } catch {}
  const anda = (ev) => passo(ev), solta = () => { alvo.removeEventListener("pointermove", anda); alvo.removeEventListener("pointerup", solta); alvo.removeEventListener("pointercancel", solta); fim(); };
  alvo.addEventListener("pointermove", anda); alvo.addEventListener("pointerup", solta); alvo.addEventListener("pointercancel", solta);
}
function arrastar(e, k, tamanho) {
  if (e.button !== 0) return;
  if (cfg.layout.modo !== "livre") {                     // as molduras são refeitas: recomeça na nova
    prepararLivre();
    const nova = secao(k).querySelector(":scope > .moldura");
    if (nova) nova.dispatchEvent(new PointerEvent("pointerdown", { pointerId: e.pointerId, button: 0, clientX: e.clientX, clientY: e.clientY }));
    return;
  }
  const c = cfg.layout.livre[k], ini = { ...c }, x0 = e.clientX, y0 = e.clientY, r = document.querySelector("#livre").getBoundingClientRect(), s = secao(k);
  const meio = (n) => Math.round(n * 2) / 2;             // encaixe de meio em meio por cento
  mover(e, (ev) => {
    const dx = (ev.clientX - x0) / r.width * 100, dy = (ev.clientY - y0) / r.height * 100;
    if (tamanho) { c.l = meio(Math.min(110, Math.max(4, ini.l + dx))); c.a = meio(Math.min(110, Math.max(3, ini.a + dy))); }
    else { c.x = meio(Math.min(96, Math.max(4 - c.l, ini.x + dx))); c.y = meio(Math.min(96, Math.max(0, ini.y + dy))); }
    s.style.left = c.x + "%"; s.style.top = c.y + "%"; s.style.width = c.l + "%"; s.style.height = c.a + "%";
    if (tamanho) redesenhar(k);
  }, () => salvarLogo());
}
function arrastarEstrela(e, i) {
  if (e.button !== 0) return;
  const m = mod("atalhos"), r = document.querySelector("#atalhos").getBoundingClientRect();
  while (m.posicoes.length <= i) m.posicoes.push([50, 50]);
  mover(e, (ev) => {
    const p = (v, a, t) => Math.round(Math.min(98, Math.max(2, (v - a) / t * 100)) * 10) / 10;
    m.posicoes[i] = [p(ev.clientX, r.left, r.width), p(ev.clientY, r.top, r.height)]; ligarEstrelas();
  }, () => salvarLogo());
}
function desenharEditor() {
  const u = document.querySelector("#editor-lista"); u.textContent = "";
  for (const k of Object.keys(ITENS)) {
    if (k === "fala" && SEM_ELA) continue;
    const falta = k === "vesper" && !VESPER.poses.length;
    u.append(el("label", { class: "linha" }, traco(ICONE_MOD[k]), el("span", {}, NOMES_CURTOS[k], falta ? SEM_ELA ? null : el("small", {}, "arte dela não instalada: fica a estrela") : null),
      el("input", { type: "checkbox", class: "chave", checked: cfg.itens.visiveis[k], onchange: (e) => { mostrarModulo(k, e.target.checked); salvar(); tudo(); } })));
  }
  document.querySelector("#desfazer").disabled = !podeDesfazer();
}
function editar(sim) {
  editando = sim;
  if (sim) { fecharConfig(); fecharGaleria(); }
  document.body.classList.toggle("editando", sim);
  document.querySelector("#editor").setAttribute("aria-hidden", String(!sim));
  if (!sim && location.hash === "#editar") history.replaceState(null, "", location.pathname);
  tudo(); molduras(); if (sim) desenharEditor();
}
document.querySelector("#concluir").onclick = () => editar(false);
document.querySelector("#desfazer").onclick = () => desfazer();
document.querySelector("#editor-galeria").onclick = () => { editar(false); abrirGaleria(); };
document.querySelector("#editor-padrao").onclick = () => { if (confirm(`Restaurar o padrão do estilo “${nomeEstilo(ativo)}”?\nOs outros estilos, atalhos, tarefas e notas ficam como estão.`)) restaurarEstilo(); };
addEventListener("keydown", (e) => {
  if (!editando) return;
  if (e.key === "Escape") editar(false);
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); desfazer(); }
});
// Editando, clicar ou arrastar um atalho mexe no layout: não abre o site.
for (const ev of ["click", "dragstart"]) document.querySelector("#atalhos").addEventListener(ev, (e) => { if (editando && !e.target.closest(".acoes, .mais")) { e.preventDefault(); e.stopPropagation(); } }, true);
let tJanela = 0;
addEventListener("resize", () => { clearTimeout(tJanela); tJanela = setTimeout(() => { if (cfg.layout.modo === "livre") { aplicarLivre(); desenharAtalhos(); ajustarTextos(); } }, 80); });
