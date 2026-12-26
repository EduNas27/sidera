/* Sidera — estilos: trocar, prévia, os meus, exportar/importar e a galeria.
 * Os prontos vêm de estilos/*.json (o app Sidera junta todos em dados/estilos.js): um arquivo novo aparece sozinho. */
"use strict";

const ESTILOS = window.SIDERA_ESTILOS || {};
const estiloDe = (id) => ESTILOS[id] || meus[id] || null;
const nomeEstilo = (id) => (estiloDe(id) || {}).nome || "Meu";
const listaEstilos = () => Object.keys(ESTILOS).sort((a, b) => (ESTILOS[a].ordem || 99) - (ESTILOS[b].ordem || 99)).concat(Object.keys(meus));
const copiaDe = (o) => JSON.parse(JSON.stringify(o));

// O que é da pessoa, e não do estilo, acompanha a troca.
const COMUNS = { textos: ["nome", "saudacoes", "frases", "citacao", "autor", "falas", "formato24", "segundos", "data"], busca: ["buscador", "personalizado", "novaAba"], avatar: ["fonte"] };
function herdar(novo, de) {
  for (const [g, ks] of Object.entries(COMUNS)) for (const k of ks) novo[g][k] = copiaDe(de[g][k]);
  return novo;
}
function original(id) {                                  // como o estilo é antes de qualquer mudança
  const e = estiloDe(id) || {};
  const c = limparCfg(mesclar(PADRAO, id === "meu" ? ler("meu-original", null) || e.config : e.config));
  if (!VESPER.poses.length && c.itens.visiveis.vesper) mostrarModulo("vesper", false, c);     // sem a arte dela, sem buraco
  return c;
}
const comoEsta = (id) => id === ativo ? cfgReal() : guardados[id] ? limparCfg(mesclar(PADRAO, guardados[id])) : herdar(original(id), cfg);

let previa = null;                                       // { id, cfg, ativo } do que estava valendo
const cfgReal = () => previa ? previa.cfg : cfg;
function trocarEstilo(id) {
  terminarPrevia(false);
  if (id === ativo || !estiloDe(id) || estiloDe(id).falta) return;
  const novo = herdar(comoEsta(id), cfg);
  // só guarda o que a pessoa mudou: o estilo intocado continua vindo do arquivo dele
  if (JSON.stringify(cfg) !== JSON.stringify(herdar(original(ativo), cfg))) guardados[ativo] = cfg; else delete guardados[ativo];
  delete guardados[id];
  ativo = id; cfg = novo;
  gravar("estilos", guardados); gravar("estilo", ativo); esquecerDesfazer(); salvar(); tudo();
}
function restaurarEstilo() {
  cfg = herdar(original(ativo), cfg); salvar(); tudo();
  if (editando) desenharEditor();
  aviso(`“${nomeEstilo(ativo)}” voltou ao padrão`);
}
function verPrevia(id) {
  terminarPrevia(false);
  if (id !== ativo) { previa = { id, cfg, ativo }; const novo = comoEsta(id); ativo = id; cfg = herdar(novo, previa.cfg); }
  fecharGaleria(); tudo();
  if (!previa) return;
  document.querySelector("#previa-nome").textContent = nomeEstilo(id);
  document.body.classList.add("em-previa");
}
function terminarPrevia(redesenha = true) {
  if (!previa) return;
  ({ cfg, ativo } = previa); previa = null;
  document.body.classList.remove("em-previa");
  if (redesenha) tudo();
}
document.querySelector("#previa-usar").onclick = () => { const id = previa && previa.id; if (id) trocarEstilo(id); };
document.querySelector("#previa-voltar").onclick = () => { terminarPrevia(); abrirGaleria(); };

// ------------------------------------------------------------------ os meus
const novoId = () => "meu-" + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
function guardarMeu(nome, config, paleta) {
  const id = novoId();
  meus[id] = { nome: nome.slice(0, 40), resumo: "Estilo meu", config: copiaDe(config), ...(paleta ? { paleta } : {}) };
  if (!gravar("meus-estilos", meus)) { delete meus[id]; return null; }
  return id;
}
function pedirNome(titulo, valor) {
  return new Promise((ok) => {
    const d = document.querySelector("#dlg-nome"), f = d.querySelector("form");
    d.querySelector("h2").textContent = titulo; f.nome.value = valor; d.returnValue = "";
    d.onclose = () => ok(d.returnValue === "ok" ? f.nome.value.trim() : "");
    d.showModal(); f.nome.select();
  });
}
async function salvarComoMeu(de = ativo) {
  const nome = await pedirNome(de === ativo ? "Salvar como estilo meu" : "Duplicar estilo", nomeEstilo(de) + " (meu)");
  if (!nome) return;
  const id = guardarMeu(nome, comoEsta(de), (estiloDe(de) || {}).paleta);
  if (id) { if (de === ativo) trocarEstilo(id); desenharGaleria(); aviso(`“${nome}” salvo`); }
}
async function renomearMeu(id) {
  const nome = await pedirNome("Renomear estilo", meus[id].nome);
  if (nome) { meus[id].nome = nome.slice(0, 40); gravar("meus-estilos", meus); desenharGaleria(); }
}
function apagarMeu(id) {
  if (!meus[id] || !confirm(`Apagar o estilo “${meus[id].nome}”?`)) return;
  if (id === ativo) trocarEstilo(ESTILOS.elegante ? "elegante" : "meu");
  delete meus[id]; delete guardados[id];
  gravar("meus-estilos", meus); gravar("estilos", guardados); desenharGaleria();
}
function baixar(dados, nome) {
  const a = el("a", { href: URL.createObjectURL(new Blob([JSON.stringify(dados, null, 2)], { type: "application/json" })), download: nome });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function exportarEstilo(id) {
  const c = comoEsta(id), e = estiloDe(id) || {};
  for (const [g, ks] of Object.entries(COMUNS)) for (const k of ks) delete c[g][k];     // nome, frases e busca não saem com o estilo
  baixar({ sidera_estilo: 1, nome: nomeEstilo(id), ...(e.paleta ? { paleta: e.paleta } : {}), config: c },
    `sidera-estilo-${nomeEstilo(id).normalize("NFD").replace(/[^\w]+/g, "-").toLowerCase()}.json`);
}
const corValida = (c) => typeof c === "string" && /^#[0-9a-f]{6}$/i.test(c);
function receberEstilo(d) {                              // arquivo exportado por exportarEstilo
  const p = d.paleta && Object.keys(TEMA_PADRAO).every((k) => corValida(d.paleta[k])) && Object.values(d.paleta).every(corValida) ? d.paleta : null;
  const id = guardarMeu(String(d.nome || "Importado"), limparCfg(mesclar(PADRAO, d.config || {})), p);
  if (id) aviso(`Estilo “${meus[id].nome}” importado`);
  desenharGaleria();
}

// ------------------------------------------------------------------ miniatura: desenhada do próprio layout, então acompanha as mudanças
function miniatura(id) {
  const c = comoEsta(id), p = paletaDe(id), m = el("span", { class: "mini", "aria-hidden": "true" });
  for (const [k, v] of Object.entries(p)) m.style.setProperty("--" + k, v);
  if (estiloDe(id).falta) { m.append(el("span", { class: "m-falta" }, "♪")); return m; }
  const pl = c.fundo.planeta;
  if (c.fundo.tipo === "papel" && PAPEL.src) m.style.backgroundImage = `url("${PAPEL.src}")`;
  if (c.fundo.tipo === "ceu" && pl.r) m.append(el("span", { class: "m-planeta", style: `left:${pl.x - pl.r}%;top:${pl.y}%;width:${pl.r * 2}%` }));
  const v = c.itens.visiveis, coluna = c.layout.modo !== "livre";
  const COL = { saudacao: [32, 13, 36, 6], relogio: [36, 22, 28, 13], busca: [26, 39, 48, 7], atalhos: [26, 50, 48, 11], tarefas: [26, 65, 23, 22], notas: [51, 65, 23, 22], frase: [35, 91, 30, 4] };
  for (const k of ["vesper", ...Object.keys(v).filter((x) => x !== "vesper")]) {
    const q = coluna ? COL[k] : c.layout.livre[k] && ["x", "y", "l", "a"].map((z) => c.layout.livre[k][z]);
    if (!v[k] || !q) continue;
    const s = el("span", { class: `m-mod m-${k}`, style: `left:${q[0]}%;top:${q[1]}%;width:${q[2]}%;height:${q[3]}%` }), o = c.modulos[k] || {};
    if (coluna || o.alinhar === "centro") s.classList.add("centro");
    if (k === "relogio") { s.textContent = "21:47"; s.style.fontSize = `calc(${q[3]} * .5cqw)`; s.classList.toggle("planeta", !!o.planeta); }
    if (k === "vesper") { const po = poseDaVez(c); if (po) { s.append(el("img", { src: "dados/vesper/" + po.arquivo, alt: "", loading: "lazy" })); s.classList.toggle("busto", o.corte === "busto"); } }
    if (k === "frase" && o.grande) s.classList.add("grande");
    if (k === "atalhos") {
      const n = Math.min(o.max || 6, atalhos.length || 6, 8); s.classList.add("v-" + o.visual);
      for (let i = 0; i < n; i++) {
        const b = el("i"), a = i / n * 2 * Math.PI, pos = o.visual === "estrelas" ? o.posicoes[i] : o.visual === "orbita" ? [50 + 38 * Math.sin(a), 50 - 39 * Math.cos(a)] : null;
        if (pos) b.style.cssText = `left:${pos[0]}%;top:${pos[1]}%`;
        s.append(b);
      }
    }
    m.append(s);
  }
  return m;
}
function desenharGaleria() {
  const g = document.querySelector("#galeria-lista");
  if (!document.body.classList.contains("galeria-aberta")) return;
  g.textContent = "";
  for (const id of listaEstilos()) {
    const e = estiloDe(id), meu = !ESTILOS[id], falta = e.falta, nome = nomeEstilo(id);
    const bt = (t, fn, rotulo = `${t}: ${nome}`) => el("button", { onclick: fn, "aria-label": rotulo }, t);
    g.append(el("article", { class: "estilo" + (id === ativo ? " ativo" : "") + (falta ? " falta" : "") },
      el("button", { class: "ver", title: falta || "Ver na página antes de usar", "aria-label": "Prévia: " + nome, disabled: !!falta, onclick: () => verPrevia(id) }, miniatura(id)),
      el("div", { class: "nome" }, el("b", {}, nome), el("small", {}, falta || (guardados[id] ? e.resumo + " · com mudanças suas" : e.resumo || ""))),
      falta ? null : el("div", { class: "botoes" },
        id === ativo ? el("span", { class: "em-uso" }, "Em uso") : el("button", { class: "primario", "aria-label": "Usar " + nome, onclick: () => { trocarEstilo(id); desenharGaleria(); } }, "Usar"),
        bt("Duplicar", () => salvarComoMeu(id)), bt("Exportar", () => exportarEstilo(id)),
        meu ? bt("Renomear", () => renomearMeu(id)) : null, meu ? bt("Apagar", () => apagarMeu(id)) : null)));
  }
  document.querySelector("#tema-proprio").checked = opcoes.temaProprio;
}
function abrirGaleria() { terminarPrevia(); fecharConfig(); document.body.classList.add("galeria-aberta"); document.querySelector("#galeria").setAttribute("aria-hidden", "false"); desenharGaleria(); }
function fecharGaleria() {
  document.body.classList.remove("galeria-aberta"); document.querySelector("#galeria").setAttribute("aria-hidden", "true");
  if (location.hash === "#estilos") history.replaceState(null, "", location.pathname);
}
document.querySelector("#abrir-galeria").onclick = abrirGaleria;
document.querySelector("#abrir-editor").onclick = () => editar(true);
document.querySelector("#galeria-fechar").onclick = fecharGaleria;
document.querySelector("#galeria-salvar").onclick = () => salvarComoMeu();
document.querySelector("#galeria-importar").onclick = () => importar();
document.querySelector("#tema-proprio").onchange = (e) => { opcoes.temaProprio = e.target.checked; gravar("opcoes", opcoes); tudo(); desenharGaleria(); };
addEventListener("keydown", (e) => { if (e.key === "Escape" && !document.querySelector("dialog[open]")) { if (previa) terminarPrevia(); else if (document.body.classList.contains("galeria-aberta")) fecharGaleria(); } });
