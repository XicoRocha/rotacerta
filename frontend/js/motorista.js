// Ecrã do motorista: navegação (US08) ou só lista (US09); a última rota fica guardada para uso sem rede (NF09)
let mapa = null, camada = null, rota = null;
const params = new URLSearchParams(location.search);

function guardarLocal(chave, valor) { try { localStorage.setItem(chave, JSON.stringify(valor)); } catch (e) { /* armazenamento indisponível */ } }
function lerLocal(chave) { try { return JSON.parse(localStorage.getItem(chave)); } catch (e) { return null; } }

function hojeISO() { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; }

async function carregarMotoristas() {
  $("#data").value = params.get("data") || hojeISO();
  if (eu.perfil === "motorista") {
    // o motorista só vê a sua própria rota (US12/NF03): o nome fica fixo
    $("#motorista").innerHTML = `<option value="${eu.motorista_id}">${esc(eu.nome)}</option>`;
    $("#motorista").disabled = true; $("#motorista").hidden = true;
    return;
  }
  try {
    const ms = await api("/api/motoristas");
    $("#motorista").innerHTML = ms.filter((m) => m.nome).map((m) => `<option value="${m.id}">${esc(m.nome)}</option>`).join("");
  } catch (e) { /* sem rede: usa-se a rota guardada */ }
  if (params.get("motorista")) $("#motorista").value = params.get("motorista");
}

function mostrar(r, offline) {
  rota = r;
  $("#cartaoRota").hidden = false;
  const viagens = new Set(r.paragens.map((p) => p.perna_id)).size;
  $("#titulo").textContent = [r.motorista, r.viatura, `${r.inicio}–${r.fim}`, `${viagens} viagens`].filter(Boolean).join(" · ");
  // horário partido: um botão por período (cada período tem a sua rota)
  const periodos = r.periodos || [];
  $("#periodos").hidden = periodos.length < 2;
  $("#periodos").innerHTML = periodos.length < 2 ? "" : "<span class=\"dica\">Períodos de hoje:</span>" + periodos.map((p) =>
    `<button class="mini ${p.turno_id === r.turno_id ? "prim" : ""}" data-periodo="${p.turno_id}">${p.inicio}–${p.fim}</button>`).join("");
  aplicarModo(r.modo_preferido);
  mensagem($("#msg"), offline ? "Sem ligação: a mostrar a última rota guardada neste telemóvel." : "", "aviso");
}

// Lista agrupada por troço: cada troço tem a cor da sua linha no mapa e o botão para o Google Maps
function listaPorTroco(ul, r, navegacao) {
  ul.innerHTML = "";
  const consultas = infoConsultas(r);
  const trocos = calcularTrocos(r);
  const varios = trocos.length > 1;
  trocos.forEach((t) => {
    if (varios) {
      const ps = t.paragens.map((i) => r.paragens[i]);
      const cab = document.createElement("li");
      cab.className = "troco";
      cab.dataset.troco = t.k;
      cab.style.borderLeftColor = t.cor;
      const fx = ps.length ? `paragens ${ps[0].ordem}–${ps[ps.length - 1].ordem} · ${ps[0].hora_prevista}–${ps[ps.length - 1].hora_prevista}` : "regresso ao quartel";
      cab.innerHTML = `<span class="titulo-troco"><i style="background:${t.cor}"></i>Troço ${t.k + 1}<small>${fx}</small></span>
        <span class="linha">${navegacao ? `<button type="button" class="mini ver">Ver no mapa</button>` : ""}
        ${navegacao && t.url ? `<a class="botao mini" style="background:${t.cor};border-color:${t.cor};color:#fff" href="${t.url}" target="_blank" rel="noopener">Google Maps ▸</a>` : ""}</span>`;
      const ver = cab.querySelector(".ver");
      if (ver) ver.onclick = () => destacarTroco(t.k);
      ul.appendChild(cab);
    }
    t.paragens.forEach((i) => {
      const li = document.createElement("li");
      li.dataset.troco = t.k;
      li.innerHTML = htmlParagem(r.paragens[i], consultas[i], varios ? t.cor : null) + "<span></span>";
      ul.appendChild(li);
    });
  });
  // Rota curta (um só troço): botão único
  if (!varios && navegacao && trocos[0] && trocos[0].url) {
    $("#trocos").innerHTML = `<a class="botao" href="${trocos[0].url}" target="_blank" rel="noopener">Abrir rota no Google Maps</a>`;
  }
}

function aplicarModo(modo) {
  const lista = modo === "lista";
  $("#btnLista").classList.toggle("prim", lista);
  $("#btnNavegar").classList.toggle("teal", !lista);
  document.getElementById("mapa").style.display = lista ? "none" : "";
  $("#dicaModo").textContent = lista
    ? "Modo só lista: siga o seu caminho pela ordem indicada."
    : "Modo navegação: cada troço tem uma cor no mapa. Toque em «Google Maps» no troço para o seguir.";
  $("#trocos").innerHTML = "";
  listaPorTroco($("#listaParagens"), rota, !lista);
  if (!lista) {
    if (!mapa) { mapa = criarMapa("mapa"); camada = mapa ? L.layerGroup().addTo(mapa) : null; }
    if (mapa) { mapa.invalidateSize(); desenharRota(mapa, camada, rota); }
  }
}

async function guardarModo(modo) {
  rota.modo_preferido = modo;
  aplicarModo(modo);
  guardarLocal(`rota-${rota.motorista_id}-${rota.data}`, rota);
  try { await api(`/api/motoristas/${rota.motorista_id}`, json("PATCH", { modo_preferido: modo })); } catch (e) { /* fica guardado localmente */ }
}

async function abrir(turnoId) {
  const id = $("#motorista").value, data = $("#data").value;
  const chave = `rota-${id}-${data}` + (turnoId ? `-${turnoId}` : "");
  try {
    const r = await api(`/api/motoristas/${id}/rota?data=${data}` + (turnoId ? `&turno_id=${turnoId}` : ""));
    guardarLocal(chave, r);
    mostrar(r, false);
  } catch (e) {
    const guardada = lerLocal(chave);
    if (guardada && e.message.startsWith("Failed")) return mostrar(guardada, true);
    $("#cartaoRota").hidden = true;
    mensagem($("#msg"), e.message.startsWith("Failed") ? "Sem ligação e sem rota guardada neste telemóvel." : e.message, "aviso");
  }
}

$("#btnAbrir").onclick = () => abrir();
$("#periodos").onclick = (ev) => { const b = ev.target.closest("[data-periodo]"); if (b) abrir(Number(b.dataset.periodo)); };
$("#btnNavegar").onclick = () => guardarModo("navegacao");
$("#btnLista").onclick = () => guardarModo("lista");
sessao(["motorista", "central", "administrador"]).then(carregarMotoristas)
  .then(() => { if (eu.perfil === "motorista" || params.get("motorista")) abrir(); })
  .catch((e) => mensagem($("#msg"), e.message, "erro"));
