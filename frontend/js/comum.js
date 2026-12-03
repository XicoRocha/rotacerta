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
    throw new Error(msg);
  }
  return corpo;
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

// Mapa (Leaflet). Sem internet, a aplicação continua a funcionar sem o mapa.
function criarMapa(id) {
  if (typeof L === "undefined") {
    document.getElementById(id).innerHTML = '<p style="padding:20px;color:#5b6b7f">Mapa indisponível sem ligação à internet.</p>';
    return null;
  }
  const mapa = L.map(id).setView([41.10, -8.61], 12);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" }).addTo(mapa);
  return mapa;
}
function pino(lat, lon, texto, classe, opcoes = {}) {
  return L.marker([lat, lon], { icon: L.divIcon({ className: "", html: `<div class="pino ${classe}">${texto}</div>`, iconSize: [26, 26] }), ...opcoes });
}
function desenharRota(mapa, camada, rota) {
  if (!mapa) return;
  camada.clearLayers();
  const q = rota.quartel;
  const pts = [[q.lat, q.lon], ...rota.paragens.map((p) => [p.lat, p.lon]), [q.lat, q.lon]];
  L.polyline(pts, { color: "#0f9d8f", weight: 4, opacity: .85 }).addTo(camada);
  pino(q.lat, q.lon, "Q", "quartel").bindTooltip("Quartel").addTo(camada);
  rota.paragens.forEach((p) => pino(p.lat, p.lon, p.ordem, p.acao).bindTooltip(`${p.ordem}. ${p.acao} ${p.utente_ref} — ${p.local}`).addTo(camada));
  mapa.fitBounds(L.latLngBounds(pts), { padding: [30, 30] });
}
function listaParagens(ul, rota, acoes) {
  ul.innerHTML = "";
  rota.paragens.forEach((p, i) => {
    const li = document.createElement("li");
    li.innerHTML = `<span class="num ${p.acao}">${p.ordem}</span><span class="hora">${p.hora_prevista || ""}</span>
      <span class="local">${p.acao === "recolha" ? "Recolher" : "Entregar"} ${p.utente_ref}${p.mobilidade !== "sentado" ? " (" + p.mobilidade + ")" : ""}<small>${p.local}${p.marcado ? " · " + p.marcado : ""}</small></span>`;
    const caixa = document.createElement("span");
    if (acoes) acoes(caixa, p, i);
    li.appendChild(caixa);
    ul.appendChild(li);
  });
}
