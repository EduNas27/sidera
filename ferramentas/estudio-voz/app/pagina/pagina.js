"use strict";
const $ = id => document.getElementById(id);
const DESCRICAO = "Brazilian woman in her mid 30s, native Brazilian Portuguese accent, low soft velvety voice, slightly husky, sultry, calm and commanding, slow and fluid, amused smile";
const FALA = "Olha só quem resolveu aparecer. Já passou da meia-noite e você ainda está mexendo nas cores do tema. Salva isso agora, bebe uma água e vem conversar comigo. Muito bem. Viu como é fácil quando você me escuta?";
const AJUSTES = { "mais suave": "softer and gentler", "mais grave": "deeper, lower pitch", "mais mandona": "more commanding and assertive",
  "mais carinhosa": "warmer and more affectionate", "mais lenta": "slower pace with longer pauses", "mais natural": "natural, conversational, not theatrical" };
const FRASES = ["Bom dia! O computador já está pronto, e hoje a tarde vai ser de chuva.",
  "Gente, que delícia de café. Você dormiu direito ou ficou de novo até tarde?",
  "Desliga isso, vai descansar. Amanhã a gente termina com calma, está bom?"];
const QUALIDADE = { rapida: "rápida", normal: "normal", alta: "alta" };

async function api(caminho, metodo = "GET", corpo) {
  let r;
  try {
    r = await fetch("/api/" + caminho, { method: metodo, headers: { "X-Estudio": "vesper", ...(corpo && { "Content-Type": "application/json" }) }, body: corpo && JSON.stringify(corpo) });
  } catch { throw Error("O estúdio não respondeu. Abra de novo pelo menu de aplicativos."); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw Error(typeof d.detail === "string" ? d.detail : "Confira os campos e tente de novo.");
  return d;
}
function el(tag, props = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in e ? e[k] = v : e.setAttribute(k, v);
  e.append(...filhos.filter(f => f != null));
  return e;
}
let apagar;
function recado(t) { $("recado").textContent = t; clearTimeout(apagar); apagar = setTimeout(() => $("recado").textContent = "", 5000); }
const tentar = f => async (...a) => { try { return await f(...a); } catch (e) { recado(e.message); } };
const tempo = s => s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, "0")} s`;
const seg = s => s.toFixed(1).replace(".", ",") + " s";
const audioDe = arq => "/api/audio/" + encodeURIComponent(arq);

// --- abas
const abas = [...document.querySelectorAll("[role=tab]")];
function abrir(aba, focar) {
  for (const a of abas) {
    const sim = a === aba;
    a.setAttribute("aria-selected", sim); a.tabIndex = sim ? 0 : -1;
    $(a.getAttribute("aria-controls")).hidden = !sim;
  }
  if (focar) aba.focus();
  history.replaceState(null, "", "#" + aba.getAttribute("aria-controls"));
  if (aba.id !== "t-criar") carregarVozes();
  if (aba.id === "t-falar") api("aquecer", "POST").catch(() => {});
}
abas.forEach((a, i) => {
  a.onclick = () => abrir(a);
  a.onkeydown = e => { const p = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (p) abrir(abas[(i + p + abas.length) % abas.length], true); };
});

// --- criar
const guardado = (k, v) => localStorage.getItem(k) ?? v;
$("descricao").value = guardado("descricao", DESCRICAO);
$("fala").value = guardado("fala", FALA);
const botoes = Object.entries(AJUSTES).map(([nome, ingles]) => {
  const b = el("button", { type: "button", textContent: nome });
  b.onclick = () => {
    const d = $("descricao"), com = ", " + ingles;
    d.value = d.value.includes(ingles) ? d.value.replace(com, "").replace(ingles, "").trim() : (d.value.trim() ? d.value.trim() + com : ingles);
    mexeu();
  };
  $("ajustes").append(b);
  return [b, ingles];
});
function mexeu() {
  localStorage.setItem("descricao", $("descricao").value); localStorage.setItem("fala", $("fala").value);
  for (const [b, ingles] of botoes) b.setAttribute("aria-pressed", $("descricao").value.includes(ingles));
  const n = $("fala").value.trim().length;
  $("letras").textContent = `${n} de 600 letras`;
  // medido neste ThinkPad: por passo de 0,16 s de fala, conforme a qualidade
  const cada = n * .37 * { rapida: RITMO[0], normal: RITMO[1], alta: RITMO[2] }[$("qualidade").value];
  $("previsao").textContent = n > 1 ? `Deve levar uns ${Math.max(1, Math.round((cada * $("quantidade").value + 60) / 60))} min no total.` : "";
}
const RITMO = [2.2, 3, 4.6];
for (const id of ["descricao", "fala", "quantidade", "qualidade"]) $(id).oninput = mexeu;
$("restaurar").onclick = () => { $("descricao").value = DESCRICAO; mexeu(); };
$("repetir").onchange = () => { $("caixa-semente").hidden = !$("repetir").checked; $("semente").required = $("repetir").checked; };
$("f-criar").onsubmit = tentar(async e => {
  e.preventDefault();
  if ($("fala").value.trim().length < 2) throw Error("Escreva o que ela vai dizer.");
  $("gerar").disabled = true;
  try {
    await api("vozes", "POST", { descricao: $("descricao").value, fala: $("fala").value, quantidade: +$("quantidade").value,
      qualidade: $("qualidade").value, semente: $("repetir").checked ? +$("semente").value : null });
    await atualizar();
  } finally { $("gerar").disabled = false; }
});
$("limpar").onclick = tentar(async () => { await api("fila/limpar", "POST"); await atualizar(); });

const linhas = new Map();
let prontas = null;
function linhaFila(i) {
  let l = linhas.get(i.id);
  if (!l) {
    l = { nome: el("strong"), info: el("div", { className: "dica num" }), barra: el("progress", { max: 100 }), cancelar: el("button", { type: "button", textContent: "Cancelar" }), som: null };
    l.barra.setAttribute("aria-label", "Progresso");
    l.cancelar.onclick = tentar(async () => { l.cancelar.disabled = true; await api(`vozes/${i.id}/cancelar`, "POST"); await atualizar(); });
    l.li = el("li", {}, el("div", { className: "cab" }, l.nome, l.cancelar), l.barra, l.info);
    linhas.set(i.id, l);
  }
  const ativa = ["fila", "carregando", "gerando"].includes(i.estado);
  l.nome.textContent = `Semente ${i.semente}, ${QUALIDADE[i.qualidade]}`;
  l.cancelar.hidden = !ativa; l.barra.hidden = !["carregando", "gerando"].includes(i.estado);
  if (i.estado === "carregando") l.barra.removeAttribute("value"); else l.barra.value = i.progresso;
  l.info.className = "dica num" + (i.estado === "erro" ? " erro" : i.estado === "pronta" ? " bom" : "");
  l.info.textContent = { fila: "Esperando a vez", carregando: `Carregando o modelo, ${tempo(i.decorrido)}`,
    gerando: `${i.progresso}%, ${tempo(i.decorrido)}` + (i.falta != null ? `, faltam uns ${tempo(i.falta)}` : ""),
    pronta: `Pronta em ${tempo(i.decorrido)}`, cancelada: "Cancelada", erro: i.motivo }[i.estado];
  if (i.estado === "pronta" && !l.som) l.li.append(l.som = el("audio", { controls: true, preload: "metadata", src: audioDe(i.arquivo) }));
  return l.li;
}
async function atualizar() {
  const e = await api("estado");
  $("memoria").textContent = `${e.ram.toFixed(1).replace(".", ",")} GB livres` + (e.vox || e.fala ? ", modelo carregado" : "");
  const ids = new Set(e.fila.map(i => i.id));
  for (const [id, l] of linhas) if (!ids.has(id)) { l.li.remove(); linhas.delete(id); }
  for (const i of e.fila) { const li = linhaFila(i); if (!li.isConnected) $("fila").prepend(li); }
  $("fila-vazia").hidden = e.fila.length > 0;
  $("limpar").hidden = !e.fila.some(i => ["pronta", "cancelada", "erro"].includes(i.estado));
  const agora = e.fila.filter(i => i.estado === "pronta").length;
  if (prontas !== null && agora > prontas) { recado("Voz pronta."); if ($("criar").hidden) carregarVozes(); }
  prontas = agora;
  return e;
}
let caiu = false;
(async function seguir() {
  try { await atualizar(); caiu = false; } catch (e) { if (!caiu) recado(e.message); caiu = true; $("memoria").textContent = "estúdio parado"; }
  setTimeout(seguir, 1000);
})();

// --- minhas vozes
function confirmar(titulo, texto, sim) {
  $("c-titulo").textContent = titulo; $("c-texto").textContent = texto; $("c-sim").textContent = sim;
  $("confirmar").returnValue = "nao"; $("confirmar").showModal();
  return new Promise(r => $("confirmar").onclose = () => r($("confirmar").returnValue === "sim"));
}
function cartao(v) {
  const caminho = "vozes/" + encodeURIComponent(v.arquivo);
  const estrela = el("button", { type: "button", className: "estrela", textContent: v.favorito ? "★" : "☆", title: "Favorita" });
  estrela.setAttribute("aria-pressed", v.favorito); estrela.setAttribute("aria-label", "Favorita");
  estrela.onclick = tentar(async () => { await api(caminho, "PATCH", { favorito: !v.favorito }); await carregarVozes(); });
  const nome = el("input", { type: "text", className: "nome", value: v.nome, maxLength: 80 });
  nome.setAttribute("aria-label", "Nome da voz");
  nome.onkeydown = e => { if (e.key === "Enter") { salvar(); nome.blur(); } if (e.key === "Escape") { nome.value = v.nome; nome.blur(); } };
  const salvar = tentar(async () => {
    const n = nome.value.trim();
    if (!n) nome.value = v.nome;
    else if (n !== v.nome) { v.nome = n; await api(caminho, "PATCH", { nome: n }); recado("Nome salvo."); }
  });
  nome.onchange = salvar;
  const usar = el("button", { type: "button", className: "principal", textContent: "Usar como voz da Vésper" });
  usar.onclick = tentar(async () => { await api(caminho + "/vesper", "POST"); await carregarVozes(); recado(`${v.nome} agora é a voz da Vésper. A anterior ficou guardada.`); });
  const testar = el("button", { type: "button", textContent: "Testar fala" });
  testar.onclick = async () => { abrir($("t-falar")); await carregarVozes(); $("qual").value = v.arquivo; };
  const baixar = el("a", { className: "botao", href: audioDe(v.arquivo) + "?baixar=1", textContent: "Baixar" }); baixar.setAttribute("download", "");
  const excluir = el("button", { type: "button", className: "perigo", textContent: "Excluir" });
  excluir.onclick = tentar(async () => {
    if (await confirmar(`Excluir ${v.nome}?`, "O áudio sai da pasta vesper-vozes e não dá para desfazer.", "Excluir")) { await api(caminho, "DELETE"); await carregarVozes(); recado("Voz excluída."); }
  });
  const det = el("details", {}, el("summary", { textContent: "Como foi feita" }));
  if (v.semente) {
    const repetir = el("button", { type: "button", className: "link", textContent: "Usar esta receita em Criar voz" });
    repetir.onclick = () => {
      $("descricao").value = v.descricao; $("fala").value = v.fala; $("qualidade").value = v.qualidade; $("quantidade").value = "1";
      $("repetir").checked = true; $("repetir").onchange(); $("semente").value = v.semente; mexeu(); abrir($("t-criar"));
    };
    det.append(el("p", { textContent: "Descrição: " + (v.descricao || "sem descrição") }), el("p", { textContent: "Texto: " + v.fala }),
      el("p", { textContent: `Semente ${v.semente}, qualidade ${QUALIDADE[v.qualidade]}, levou ${tempo(v.levou)}` }), repetir);
  } else det.append(el("p", { textContent: "Este áudio não foi feito nesta página, então não há descrição nem semente guardadas." }));
  return el("li", {}, el("div", { className: "cab" }, estrela, nome, el("span", { className: "fraco", textContent: new Date(v.criada * 1000).toLocaleDateString("pt-BR") })),
    el("audio", { controls: true, preload: "metadata", src: audioDe(v.arquivo) }), el("div", { className: "linha botoes" }, usar, testar, baixar, excluir), det);
}
const carregarVozes = tentar(async () => {
  const { vozes, vesper } = await api("vozes");
  $("lista").replaceChildren(...vozes.map(cartao));
  $("lista-vazia").hidden = vozes.length > 0;
  $("escolhida").textContent = vesper.nome ? `Voz da Vésper agora: ${vesper.nome}` : "A Vésper ainda não tem voz. Escolha uma abaixo.";
  const antes = $("qual").value;
  $("qual").replaceChildren(...vozes.map(v => el("option", { value: v.arquivo, textContent: (v.favorito ? "★ " : "") + v.nome })), el("option", { value: "", textContent: "Kokoro Voz 3 (sem trocar o timbre)" }));
  if ([...$("qual").options].some(o => o.value === antes) && antes) $("qual").value = antes;
});

// --- testar fala: toca cada frase assim que fica pronta
FRASES.forEach((f, i) => { const b = el("button", { type: "button", textContent: `Frase ${i + 1}`, title: f }); b.onclick = () => $("texto").value = f; $("frases").append(b); });
let vez = 0;
const tocador = new Audio();
const dormir = ms => new Promise(r => setTimeout(r, ms));
function calar() { vez++; tocador.pause(); $("calar").hidden = true; $("falar-ja").disabled = $("comparar").disabled = false; }
$("calar").onclick = () => { calar(); $("situacao").textContent = "Parado."; };
async function falar(voz, nome) {
  if (!$("texto").value.trim()) throw Error("Escreva o que ela vai falar.");
  calar(); $("ultima").pause();
  const minha = vez, inicio = performance.now();
  $("falar-ja").disabled = $("comparar").disabled = true; $("calar").hidden = false; $("situacao").className = "";
  $("situacao").textContent = "Preparando…";
  try {
    const { id } = await api("falar", "POST", { voz, texto: $("texto").value });
    const base = `/api/falar/${id}/`;
    let n = 0, comecou = null, f;
    while (minha === vez) {
      f = await api("falar/" + id);
      if (f.estado === "erro") throw Error(f.motivo);
      if (n < f.partes) {
        tocador.src = `${base}${n++}.wav`;
        const acabou = new Promise(r => { tocador.onended = tocador.onerror = tocador.onpause = r; });
        await tocador.play();
        if (comecou === null) { comecou = (performance.now() - inicio) / 1000; $("situacao").textContent = `Começou a falar em ${seg(comecou)}` + (f.carregou > 1 ? `, sendo ${seg(f.carregou)} só para carregar o modelo.` : "."); }
        await acabou;
      } else if (f.estado === "pronta") break;
      else await dormir(80);
    }
    if (minha !== vez) return;
    $("ultima").src = base + "tudo.wav"; $("ultima").hidden = false;
    const ouvir = el("button", { type: "button", textContent: "▶" }); ouvir.setAttribute("aria-label", "Ouvir " + nome);
    const som = base + "tudo.wav"; ouvir.onclick = () => { $("ultima").src = som; $("ultima").play().catch(() => recado("Esse teste já foi descartado.")); };
    $("medidas").prepend(el("tr", {}, el("td", { textContent: nome }), el("td", { textContent: seg(comecou) + (f.carregou > 1 ? " (carregando)" : "") }),
      el("td", { textContent: `${seg(f.duracao)} em ${seg(f.segundos)}` }), el("td", {}, ouvir)));
    while ($("medidas").children.length > 6) $("medidas").lastChild.remove();
    $("sem-medidas").hidden = true;
  } catch (e) { if (minha === vez) { $("situacao").textContent = e.message; $("situacao").className = "erro"; } }
  finally { if (minha === vez) calar(); }
}
$("f-falar").onsubmit = tentar(async e => { e.preventDefault(); const s = $("qual"); await falar(s.value, s.selectedOptions[0].textContent.split(" (")[0]); });
$("comparar").onclick = tentar(() => falar("", "Kokoro Voz 3"));

mexeu(); carregarVozes();
abrir(abas.find(a => "#" + a.getAttribute("aria-controls") === location.hash) || abas[0]);
