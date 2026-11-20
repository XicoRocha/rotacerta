// Ecrã do motorista: navegação (US08) ou só lista (US09); a última rota fica guardada para uso sem rede (NF09)
let mapa = null, camada = null, rota = null;
const params = new URLSearchParams(location.search);

function guardarLocal(chave, valor) { try { localStorage.setItem(chave, JSON.stringify(valor)); } catch (e) { /* armazenamento indisponível */ } }
function lerLocal(chave) { try { return JSON.parse(localStorage.getItem(chave)); } catch (e) { return null; } }

async function carregarMotoristas() {
  try {
    const ms = await api("/api/motoristas");
    $("#motorista").innerHTML = ms.map((m) => `<option value="${m.id}">${m.nome}</option>`).join("");
  } catch (e) { /* sem rede: usa-se a rota guardada */ }
  if (params.get("motorista")) $("#motorista").value = params.get("motorista");
  if (params.get("data")) $("#data").value = params.get("data");
}

function mostrar(r, offline) {
  rota = r;
  $("#cartaoRota").hidden = false;
  $("#titulo").textContent = `${r.motorista} · ${r.viatura} · ${r.inicio}–${r.fim} · ${r.paragens.length / 2} viagens`;
  listaParagens($("#listaParagens"), r);
  aplicarModo(r.modo_preferido);
  mensagem($("#msg"), offline ? "Sem ligação: a mostrar a última rota guardada neste telemóvel." : "", "aviso");
}

function aplicarModo(modo) {
  const lista = modo === "lista";
  $("#btnLista").classList.toggle("prim", lista);
  $("#btnNavegar").classList.toggle("teal", !lista);
  document.getElementById("mapa").style.display = lista ? "none" : "";
  $("#dicaModo").textContent = lista ? "Modo só lista: siga o seu caminho pela ordem indicada." : "Modo navegação: abra cada troço na app de navegação.";
  $("#trocos").innerHTML = lista ? "" : rota.ligacoes_navegacao.map((u, k) => `<a class="botao" href="${u}" target="_blank">Abrir troço ${k + 1} no Google Maps</a>`).join(" ");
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

async function abrir() {
  const id = $("#motorista").value, data = $("#data").value;
  const chave = `rota-${id}-${data}`;
  try {
    const r = await api(`/api/motoristas/${id}/rota?data=${data}`);
    guardarLocal(chave, r);
    mostrar(r, false);
  } catch (e) {
    const guardada = lerLocal(chave);
    if (guardada && e.message.startsWith("Failed")) return mostrar(guardada, true);
    $("#cartaoRota").hidden = true;
    mensagem($("#msg"), e.message.startsWith("Failed") ? "Sem ligação e sem rota guardada neste telemóvel." : e.message, "aviso");
  }
}

$("#btnAbrir").onclick = abrir;
$("#btnNavegar").onclick = () => guardarModo("navegacao");
$("#btnLista").onclick = () => guardarModo("lista");
carregarMotoristas().then(() => { if (params.get("motorista")) abrir(); });
