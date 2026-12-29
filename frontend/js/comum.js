// Funções partilhadas pelos ecrãs do RotaCerta
const $ = (s) => document.querySelector(s);

async function api(url, opcoes = {}) {
  const r = await fetch(url, opcoes);
  let corpo = null;
  try { corpo = await r.json(); } catch (e) { /* sem corpo */ }
  if (!r.ok) {
    const d = corpo && corpo.detail;
    let msg = (d && d.mensagem) || (typeof d === "string" ? d : `Erro ${r.status}`);
    if (d && d.erros) msg += ": " + d.erros.map((e) => `linha ${e.linha}, ${e.campo} — ${e.mensagem}`).join("; ");
    // sessão terminada a meio do trabalho: volta-se ao ecrã de entrada e depois a esta página
    if (r.status === 401 && !url.startsWith("/api/auth/") && location.pathname !== "/entrar.html") irParaEntrada();
    const erro = new Error(msg); erro.status = r.status;
    throw erro;
  }
  return corpo;
}

// ---------- Login por perfil (US12/NF03) ----------
const INICIO_DO_PERFIL = { administrador: "/", central: "/", direcao: "/direcao.html", motorista: "/motorista.html" };
const LIGACOES_TOPO = [
  ["/", "Central", ["administrador", "central"]],
  ["/motorista.html", "Motorista", ["administrador", "central"]],
  ["/direcao.html", "Direção", ["administrador", "central", "direcao"]],
  ["/contas.html", "Contas", ["administrador"]],
  ["/docs", "API", ["administrador"]],
];
let eu = null, _sessao = null;
function irParaEntrada() {
  location.replace("/entrar.html?voltar=" + encodeURIComponent(location.pathname + location.search + location.hash));
}
// Cada página chama sessao([...perfis que a podem abrir]); devolve sempre a mesma promessa.
function sessao(perfis) { return _sessao || (_sessao = exigirSessao(perfis)); }
async function exigirSessao(perfis) {
  try {
    eu = await api("/api/auth/eu");
    try { localStorage.setItem("rotacerta-eu", JSON.stringify(eu)); } catch (e) { /* sem armazenamento */ }
  } catch (e) {
    if (e.status === 401) { irParaEntrada(); return new Promise(() => {}); }
    // sem rede (ex.: motorista sem dados móveis): usa-se quem entrou da última vez, para ver a rota guardada
    try { eu = JSON.parse(localStorage.getItem("rotacerta-eu")); } catch (x) { eu = null; }
    if (!eu) throw e;
  }
  if (!perfis.includes(eu.perfil)) { location.replace(INICIO_DO_PERFIL[eu.perfil]); return new Promise(() => {}); }
  montarTopo();
  return eu;
}
function montarTopo() {
  const nav = document.querySelector("header.topo nav");
  if (!nav) return;
  const aqui = location.pathname === "/index.html" ? "/" : location.pathname;
  nav.innerHTML = LIGACOES_TOPO.filter(([, , p]) => p.includes(eu.perfil))
    .map(([url, nome]) => `<a href="${url}" class="${url === aqui ? "ativo" : ""}">${nome}</a>`).join("") +
    `<span class="quem" title="${esc(eu.nome_perfil)}">${esc(eu.nome)}<small>${esc(eu.nome_perfil)}</small></span>` +
    (eu.perfil !== "motorista" ? `<button class="mini" id="btnMinhaPalavraPasse" title="Mudar a minha palavra-passe">🔑</button>` : "") +
    `<button class="mini" id="btnSair">Sair</button>`;
  $("#btnSair").onclick = async () => {
    try { await api("/api/auth/sair", { method: "POST" }); } catch (e) { /* sai na mesma */ }
    try { localStorage.removeItem("rotacerta-eu"); } catch (e) { /* sem armazenamento */ }
    location.replace("/entrar.html");
  };
  if ($("#btnMinhaPalavraPasse")) $("#btnMinhaPalavraPasse").onclick = abrirMudarPalavraPasse;
}
function abrirMudarPalavraPasse() {
  let d = $("#dlgPalavraPasse");
  if (!d) {
    document.body.insertAdjacentHTML("beforeend", `<dialog id="dlgPalavraPasse" class="dialogo"><form method="dialog">
      <h2>Mudar a minha palavra-passe</h2>
      <label>Palavra-passe atual<input type="password" id="ppAtual" autocomplete="current-password" required></label>
      <label>Nova (pelo menos 8 caracteres)<input type="password" id="ppNova" autocomplete="new-password" minlength="8" required></label>
      <label>Repetir a nova<input type="password" id="ppRepetir" autocomplete="new-password" minlength="8" required></label>
      <div id="msgPalavraPasse"></div>
      <div class="linha"><button class="prim" id="ppGuardar" value="guardar">Guardar</button><button value="cancelar" formnovalidate>Cancelar</button></div>
    </form></dialog>`);
    d = $("#dlgPalavraPasse");
    $("#ppGuardar").onclick = async (ev) => {
      ev.preventDefault();
      if ($("#ppNova").value !== $("#ppRepetir").value) return mensagem($("#msgPalavraPasse"), "As duas palavras-passe novas não são iguais.", "erro");
      try {
        await api("/api/auth/palavra-passe", json("POST", { atual: $("#ppAtual").value, nova: $("#ppNova").value }));
        mensagem($("#msgPalavraPasse"), "Palavra-passe mudada. As outras sessões abertas com esta conta foram fechadas.");
        setTimeout(() => d.close(), 1500);
      } catch (e) { mensagem($("#msgPalavraPasse"), e.message, "erro"); }
    };
  }
  d.querySelectorAll("input").forEach((i) => { i.value = ""; }); mensagem($("#msgPalavraPasse"), "");
  d.showModal();
}
const json = (metodo, corpo) => ({ method: metodo, headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) });

function mensagem(el, texto, tipo = "ok") {
  el.innerHTML = "";
  if (!texto) return;
  const d = document.createElement("div");
  d.className = `msg ${tipo}`;
  d.style.whiteSpace = "pre-line";
  d.textContent = texto;
  el.appendChild(d);
}

function minutosParaHoras(m) { return `${Math.floor(m / 60)}h${String(m % 60).padStart(2, "0")}`; }
function hhmm(m) { return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; }
function emMinutos(h) { if (!h) return null; const [a, b] = h.split(":").map(Number); return a * 60 + b; }
function esc(t) { return String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

// ---------- Utente e consulta ----------

// Usa o nome quando o backend o enviar (campo utente_nome); senão, o código.
function nomeUtente(p) { return p.utente_nome || p.utente_ref; }

// Para cada paragem, diz a que horas é a consulta (ida) ou a que horas o utente sai (regresso).
// A hora da consulta só vem na entrega; junta-se recolha e entrega pela perna_id.
function infoConsultas(rota) {
  const porPerna = {};
  rota.paragens.forEach((p) => { (porPerna[p.perna_id] ||= {})[p.acao] = p; });
  return rota.paragens.map((p) => {
    const par = porPerna[p.perna_id] || {};
    const hora = emMinutos(p.hora_prevista);
    if (p.tipo === "ida") {
      const c = par.entrega ? par.entrega.marcado_ate : null;
      if (c == null) return { texto: "Sem hora de consulta indicada", classe: "neutro" };
      if (p.acao === "recolha") return { texto: `Consulta às ${hhmm(c)} · ${par.entrega.local}`, classe: "ok" };
      const folga = c - hora;
      if (folga < 0) return { texto: `Consulta às ${hhmm(c)} · chega ${-folga} min atrasado`, classe: "atraso" };
      return { texto: `Consulta às ${hhmm(c)} · chega ${folga} min antes`, classe: "ok" };
    }
    // Regresso
    const pronto = par.recolha ? par.recolha.marcado_desde : null;
    if (p.acao === "recolha") {
      if (pronto == null) return { texto: "Regresso a casa", classe: "regresso" };
      const espera = hora - pronto;
      if (espera > 20) return { texto: `Regresso · pronto às ${hhmm(pronto)} · espera ${espera} min`, classe: "atraso" };
      return { texto: `Regresso · pronto às ${hhmm(pronto)}`, classe: "regresso" };
    }
    return { texto: "Regresso a casa", classe: "regresso" };
  });
}

// ---------- Troços (cada ligação do Google Maps é um troço) ----------

const CORES_TROCO = ["#0f9d8f", "#e67e22", "#8e44ad", "#d81b60", "#2e7d32", "#6d4c41"];
const corTroco = (k) => CORES_TROCO[k % CORES_TROCO.length];

// Devolve [{k, inicio, fim, cor, url, paragens:[índices]}]. Os pontos são [quartel, ...paragens, quartel];
// cada troço vai do ponto inicio ao ponto fim. A paragem de fim pertence ao troço que lá termina.
function calcularTrocos(rota) {
  const nPontos = rota.paragens.length + 2;
  const urls = rota.ligacoes_navegacao || [];
  let segmentos = urls.map((u) => {
    try { const w = new URL(u).searchParams.get("waypoints"); return (w ? w.split("|").length : 0) + 1; }
    catch (e) { return null; }
  });
  if (!segmentos.length || segmentos.includes(null) || segmentos.reduce((a, b) => a + b, 0) !== nPontos - 1) {
    segmentos = []; // não bate certo com as ligações: divide em blocos de 10 (limite do Google Maps)
    for (let s = nPontos - 1; s > 0; s -= 10) segmentos.push(Math.min(10, s));
  }
  const trocos = [];
  let inicio = 0;
  segmentos.forEach((s, k) => {
    const fim = inicio + s;
    const paragens = [];
    for (let i = inicio + 1; i <= Math.min(fim, rota.paragens.length); i++) paragens.push(i - 1);
    trocos.push({ k, inicio, fim, cor: corTroco(k), url: urls[k] || null, paragens });
    inicio = fim;
  });
  return trocos;
}

// ---------- Mapa (Leaflet). Sem internet, a aplicação continua a funcionar sem o mapa. ----------

function criarMapa(id) {
  if (typeof L === "undefined") {
    document.getElementById(id).innerHTML = '<p style="padding:20px;color:#5b6b7f">Mapa indisponível sem ligação à internet.</p>';
    return null;
  }
  const mapa = L.map(id).setView([41.10, -8.61], 12);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors' }).addTo(mapa);
  return mapa;
}
function pino(lat, lon, texto, classe, opcoes = {}, cor = null) {
  const anel = cor ? ` style="box-shadow:0 0 0 3px ${cor},0 1px 4px rgba(0,0,0,.4)"` : "";
  return L.marker([lat, lon], { icon: L.divIcon({ className: "", html: `<div class="pino ${classe}"${anel}>${texto}</div>`, iconSize: [26, 26] }), ...opcoes });
}
// Seta a meio de um segmento, a apontar no sentido da marcha
function seta(a, b, cor) {
  const ang = Math.atan2(b[0] - a[0], (b[1] - a[1]) * Math.cos((a[0] * Math.PI) / 180)) * 180 / Math.PI;
  return L.marker([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], {
    interactive: false, keyboard: false,
    icon: L.divIcon({ className: "", html: `<div class="seta" style="color:${cor};transform:rotate(${-ang}deg)">➤</div>`, iconSize: [18, 18] }),
  });
}

let _desenho = null; // estado do último desenho, para destacar troços

function desenharRota(mapa, camada, rota) {
  if (!mapa) return;
  camada.clearLayers();
  const q = rota.quartel;
  const pts = [[q.lat, q.lon], ...rota.paragens.map((p) => [p.lat, p.lon]), [q.lat, q.lon]];
  const trocos = calcularTrocos(rota);
  const consultas = infoConsultas(rota);

  const grupos = trocos.map((t) => {
    const troco = pts.slice(t.inicio, t.fim + 1);
    const g = { k: t.k, camadas: [], pinos: [], bounds: L.latLngBounds(troco) };
    g.camadas.push(L.polyline(troco, { color: "#fff", weight: 9, opacity: .9 }).addTo(camada));
    g.camadas.push(L.polyline(troco, { color: t.cor, weight: 5, opacity: .95 }).addTo(camada));
    for (let i = 0; i < troco.length - 1; i++) {
      const a = troco[i], b = troco[i + 1];
      if (Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) > 0.002) g.camadas.push(seta(a, b, t.cor).addTo(camada));
    }
    t.paragens.forEach((i) => {
      const p = rota.paragens[i];
      const texto = `<b>${p.ordem}. ${p.hora_prevista || ""} — ${p.acao === "recolha" ? "Recolher" : "Entregar"} ${esc(nomeUtente(p))}</b><br>${esc(p.local)}<br>${esc(consultas[i].texto)}<br><span style="color:${t.cor}">● Troço ${t.k + 1}</span>`;
      g.pinos.push(pino(p.lat, p.lon, p.ordem, p.acao, {}, t.cor).bindTooltip(texto).addTo(camada));
    });
    return g;
  });
  pino(q.lat, q.lon, "Q", "quartel", { zIndexOffset: 1000 }).bindTooltip("Quartel").addTo(camada);

  if (mapa._legendaTrocos) mapa.removeControl(mapa._legendaTrocos);
  if (trocos.length > 1) {
    const leg = L.control({ position: "topright" });
    leg.onAdd = () => {
      const d = L.DomUtil.create("div", "legenda-trocos");
      d.innerHTML = `<strong>Troços</strong><button type="button" data-k="" class="ativo">Todos</button>` +
        trocos.map((t) => {
          const ps = t.paragens.map((i) => rota.paragens[i].ordem);
          const fx = ps.length ? `paragens ${ps[0]}–${ps[ps.length - 1]}` : "volta ao quartel";
          return `<button type="button" data-k="${t.k}"><i style="background:${t.cor}"></i>Troço ${t.k + 1} <small>${fx}</small></button>`;
        }).join("");
      d.querySelectorAll("button").forEach((b) => { b.onclick = () => destacarTroco(b.dataset.k === "" ? null : Number(b.dataset.k)); });
      L.DomEvent.disableClickPropagation(d);
      return d;
    };
    leg.addTo(mapa);
    mapa._legendaTrocos = leg;
  }

  _desenho = { mapa, grupos, todos: L.latLngBounds(pts) };
  mapa.fitBounds(_desenho.todos, { padding: [30, 30] });
}

// k = número do troço (0, 1, …) ou null para mostrar todos
function destacarTroco(k) {
  if (!_desenho) return;
  _desenho.grupos.forEach((g) => {
    const ativo = k === null || g.k === k;
    g.camadas.forEach((c) => (c.setStyle ? c.setStyle({ opacity: ativo ? .95 : .1 }) : c.setOpacity(ativo ? 1 : .1)));
    g.pinos.forEach((p) => p.setOpacity(ativo ? 1 : .25));
    if (ativo) g.camadas.forEach((c) => c.bringToFront && c.bringToFront());
  });
  const alvo = k === null ? _desenho.todos : _desenho.grupos[k].bounds;
  _desenho.mapa.fitBounds(alvo, { padding: [40, 40] });
  document.querySelectorAll(".legenda-trocos button").forEach((b) => b.classList.toggle("ativo", b.dataset.k === (k === null ? "" : String(k))));
  document.querySelectorAll("[data-troco]").forEach((el) => el.classList.toggle("apagado", k !== null && el.dataset.troco !== String(k)));
  const cab = k !== null && document.querySelector(`li.troco[data-troco="${k}"]`);
  if (cab) cab.scrollIntoView({ behavior: "smooth", block: "start" });
}

// ---------- Lista de paragens ----------

function htmlParagem(p, consulta, cor) {
  const anel = cor ? ` style="box-shadow:0 0 0 3px ${cor}"` : "";
  const mob = p.mobilidade !== "sentado" ? ` <span class="mob">${esc(p.mobilidade)}</span>` : "";
  const ref = p.utente_nome ? ` <small class="ref">${esc(p.utente_ref)}</small>` : "";
  return `<span class="num ${p.acao}"${anel}>${p.ordem}</span><span class="hora">${p.hora_prevista || ""}</span>
    <span class="local"><span class="acao">${p.acao === "recolha" ? "Recolher" : "Entregar"}</span> <strong>${esc(nomeUtente(p))}</strong>${mob}${ref}
    <small>${esc(p.local)}</small><span class="consulta ${consulta.classe}">${esc(consulta.texto)}</span></span>`;
}

function listaParagens(ul, rota, acoes) {
  ul.innerHTML = "";
  const consultas = infoConsultas(rota);
  const trocos = calcularTrocos(rota);
  const trocoDe = {};
  trocos.forEach((t) => t.paragens.forEach((i) => { trocoDe[i] = t; }));
  rota.paragens.forEach((p, i) => {
    const li = document.createElement("li");
    const t = trocoDe[i];
    li.innerHTML = htmlParagem(p, consultas[i], trocos.length > 1 && t ? t.cor : null);
    const caixa = document.createElement("span");
    if (acoes) acoes(caixa, p, i);
    li.appendChild(caixa);
    ul.appendChild(li);
  });
}
