// Abas «Horários semanais» e «Viaturas» da central (US19).
// O horário semanal serve para todos os dias; o que muda só num dia faz-se no passo 2 da distribuição do dia.
const DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];
const RE_INTERVALO = /^\s*(\d{1,2})(?:[:h.](\d{2}))?\s*h?\s*(?:-|–|—|a|às|as|até)\s*(\d{1,2})(?:[:h.](\d{2}))?\s*h?\s*$/i;
const RASCUNHO = "rotacerta-rascunho-horario-semanal";
let semanalGuardado = [], viaturasGuardadas = [], porGuardar = false, viaturasPorGuardar = false;

// ---------- horas: "07:00-15:00", "7-15", "12:00-18:00 + 21:30-23:00"; devolve minutos ou null se inválido
function minutosDoDia(texto) {
  const t = (texto || "").trim();
  if (!t || /^(folga|f|-|–)$/i.test(t)) return 0;
  const periodos = [];
  for (const p of t.split(/\s*(?:\+|\/|;|\|| e )\s*/i).filter(Boolean)) {
    const m = RE_INTERVALO.exec(p);
    if (!m || m[1] > 23 || m[3] > 24) return null;
    const i = Number(m[1]) * 60 + Number(m[2] || 0), f = Number(m[3]) * 60 + Number(m[4] || 0);
    if (f <= i) return null;
    periodos.push([i, f]);
  }
  periodos.sort((a, b) => a[0] - b[0]);
  for (let k = 1; k < periodos.length; k++) if (periodos[k][0] < periodos[k - 1][1]) return null;
  return periodos.reduce((s, [i, f]) => s + f - i, 0);
}

// ---------- horário semanal
// horário partido mostrado curto para caber na célula: "12:00-18:00 + 21:30-23:00" -> "12-18 + 21:30-23"
function compacto(d) { return d && d.includes("+") ? d.replace(/\b0?(\d{1,2}):00\b/g, "$1") : d; }
function opcoesViatura(selecionada) {
  const ativas = viaturasGuardadas.filter((v) => v.ativa || v.id === selecionada);
  return `<option value="">— nenhuma —</option>` + ativas.map((v) =>
    `<option value="${v.id}" ${v.id === selecionada ? "selected" : ""}>${esc(v.matricula)} (${v.capacidade} lug.)${v.ativa ? "" : " — indisponível"}</option>`).join("");
}

function linhaSemanal(m = { motorista: "", viatura_id: null, viatura: "", dias: ["", "", "", "", "", "", ""] }) {
  // uma viatura escrita à mão numa versão antiga e que não está na lista aparece como opção para não se perder
  const extra = !m.viatura_id && m.viatura ? `<option value="nome:${esc(m.viatura)}" selected>${esc(m.viatura)}</option>` : "";
  return `<tr>
    <td><input data-c="motorista" value="${esc(m.motorista)}" placeholder="Nome" aria-label="Motorista"></td>
    <td><select data-c="viatura" aria-label="Viatura habitual">${opcoesViatura(m.viatura_id)}${extra}</select></td>
    ${m.dias.map((d, k) => `<td class="dia"><input data-dia="${k}" value="${esc(compacto(d))}" placeholder="folga" aria-label="${DIAS[k]}"></td>`).join("")}
    <td class="num horas"></td>
    <td class="acoes"><button class="mini" data-copiar title="Copiar o horário de segunda para terça a sexta">Seg → úteis</button>
      <button class="mini" data-tirar title="Tirar do horário semanal">✕</button></td></tr>`;
}

function atualizarLinha(tr) {
  let total = 0, ok = true;
  tr.querySelectorAll("[data-dia]").forEach((inp) => {
    const m = minutosDoDia(inp.value);
    inp.classList.toggle("invalido", m === null);
    inp.classList.toggle("partido", /[+/;|]| e /i.test(inp.value));
    inp.title = m === null ? "Escreva por exemplo 07:00-15:00, ou 12:00-18:00 + 21:30-23:00; vazio = folga" : inp.value;
    if (m === null) ok = false; else total += m;
  });
  tr.querySelector(".horas").textContent = ok ? minutosParaHoras(total) : "?";
}

function desenharSemanal(lista) {
  $("#tabSemanal").innerHTML = lista.length ? lista.map((m) => linhaSemanal(m)).join("") : linhaSemanal();
  $("#tabSemanal").querySelectorAll("tr").forEach(atualizarLinha);
}

function lerSemanal() {
  return [...$("#tabSemanal").querySelectorAll("tr")].map((tr) => {
    const v = tr.querySelector('[data-c="viatura"]').value;
    return {
      motorista: tr.querySelector('[data-c="motorista"]').value.trim(),
      viatura_id: v && !v.startsWith("nome:") ? Number(v) : null,
      viatura: v.startsWith("nome:") ? v.slice(5) : "",
      dias: [...tr.querySelectorAll("[data-dia]")].map((i) => i.value.trim()),
    };
  }).filter((m) => m.motorista || m.dias.some(Boolean));
}

// o que se escreve fica também no browser até ser guardado: fechar a página por engano não perde o trabalho
function guardarRascunho() { try { localStorage.setItem(RASCUNHO, JSON.stringify({ quando: new Date().toISOString(), linhas: lerSemanal() })); } catch (e) { /* sem armazenamento */ } }
function lerRascunho() { try { return JSON.parse(localStorage.getItem(RASCUNHO)); } catch (e) { return null; } }
function apagarRascunho() { try { localStorage.removeItem(RASCUNHO); } catch (e) { /* sem armazenamento */ } }

function marcarPorGuardar(sim) {
  porGuardar = sim;
  $("#porGuardar").textContent = sim ? "Há alterações por guardar (ficam guardadas neste browser até carregar em Guardar)." : "";
  $("#btnDesfazerSemanal").disabled = !sim;
  if (sim) guardarRascunho(); else apagarRascunho();
}

function mostrarRascunho() {
  const r = lerRascunho();
  if (!r || !r.linhas || JSON.stringify(r.linhas) === JSON.stringify(lerSemanal())) { $("#rascunho").innerHTML = ""; return; }
  const quando = new Date(r.quando).toLocaleString("pt-PT", { dateStyle: "short", timeStyle: "short" });
  $("#rascunho").innerHTML = `<div class="msg aviso">Há um horário que ficou por guardar neste browser (${quando}, ${r.linhas.length} motoristas).
    <button class="mini" id="btnRecuperar">Recuperar</button> <button class="mini" id="btnDescartar">Descartar</button></div>`;
  $("#btnRecuperar").onclick = () => { desenharSemanal(r.linhas); marcarPorGuardar(true); $("#rascunho").innerHTML = ""; };
  $("#btnDescartar").onclick = () => { if (confirm("Descartar o horário que não foi guardado?")) { apagarRascunho(); $("#rascunho").innerHTML = ""; } };
}

async function carregarSemanal() {
  [semanalGuardado, viaturasGuardadas] = await Promise.all([api("/api/horario-semanal"), api("/api/viaturas")]);
  desenharSemanal(semanalGuardado);
  porGuardar = false; $("#porGuardar").textContent = ""; $("#btnDesfazerSemanal").disabled = true;
  mostrarRascunho();
  atualizarListaMotoristas();
}
function atualizarListaMotoristas() {
  $("#listaMotoristas").innerHTML = semanalGuardado.map((m) => `<option value="${esc(m.motorista)}">`).join("");
  $("#listaViaturas").innerHTML = viaturasGuardadas.filter((v) => v.ativa).map((v) => `<option value="${esc(v.matricula)}">${v.capacidade} lugares</option>`).join("");
}

function resultadoGuardado(r) {
  const dias = r.dias_atualizados.length ? ` Dias já preparados que foram atualizados: ${r.dias_atualizados.join(", ")}.` : "";
  mensagem($("#msgSemanal"), `Horário semanal guardado (${r.motoristas} motoristas). Vale para todos os dias a partir de agora.${dias}`);
}

$("#tabSemanal").addEventListener("input", (ev) => { atualizarLinha(ev.target.closest("tr")); marcarPorGuardar(true); });
$("#tabSemanal").addEventListener("change", () => marcarPorGuardar(true));
$("#tabSemanal").addEventListener("click", (ev) => {
  const tr = ev.target.closest("tr");
  if (ev.target.closest("[data-copiar]")) {
    const seg = tr.querySelector('[data-dia="0"]').value;
    for (let k = 1; k <= 4; k++) tr.querySelector(`[data-dia="${k}"]`).value = seg;
    atualizarLinha(tr); marcarPorGuardar(true);
  } else if (ev.target.closest("[data-tirar]")) {
    const nome = tr.querySelector('[data-c="motorista"]').value || "esta linha";
    if (!confirm(`Tirar ${nome} do horário semanal? (Só fica gravado quando carregar em «Guardar horário semanal».)`)) return;
    tr.remove();
    if (!$("#tabSemanal").children.length) $("#tabSemanal").innerHTML = linhaSemanal();
    marcarPorGuardar(true);
  }
});
$("#btnMaisMotorista").onclick = () => {
  $("#tabSemanal").insertAdjacentHTML("beforeend", linhaSemanal());
  const tr = $("#tabSemanal").lastElementChild; atualizarLinha(tr); tr.querySelector("input").focus();
};
$("#btnDesfazerSemanal").onclick = () => {
  if (!confirm("Desfazer as alterações e voltar ao horário guardado?")) return;
  desenharSemanal(semanalGuardado); marcarPorGuardar(false); mensagem($("#msgSemanal"), "");
};
$("#btnGuardarSemanal").onclick = async () => {
  try {
    const r = await api("/api/horario-semanal", json("PUT", { motoristas: lerSemanal() }));
    apagarRascunho(); await carregarSemanal(); resultadoGuardado(r);
  } catch (e) { mensagem($("#msgSemanal"), e.message, "erro"); }
};
$("#btnImportarSemanal").onclick = async () => {
  const f = $("#ficheiroSemanal").files[0];
  if (!f) return mensagem($("#msgSemanal"), "Escolha primeiro o ficheiro CSV.", "aviso");
  if (!confirm("Importar substitui o horário semanal inteiro. Continuar?")) return;
  const fd = new FormData(); fd.append("ficheiro", f);
  try { const r = await api("/api/horario-semanal/importar", { method: "POST", body: fd }); apagarRascunho(); await carregarSemanal(); resultadoGuardado(r); }
  catch (e) { mensagem($("#msgSemanal"), e.message, "erro"); }
};
$("#btnSemanalExemplo").onclick = async () => {
  if (semanalGuardado.length && !confirm("Substituir o horário semanal pelo de exemplo (Motoristas A a E)?")) return;
  try { const r = await api("/api/horario-semanal/exemplo", { method: "POST" }); apagarRascunho(); await carregarSemanal(); resultadoGuardado(r); }
  catch (e) { mensagem($("#msgSemanal"), e.message, "erro"); }
};

// ---------- viaturas
function linhaViatura(v = { id: null, matricula: "", tipo: "VDTD", capacidade: 4, ativa: true, habitual_de: 0 }) {
  return `<tr data-id="${v.id ?? ""}">
    <td><input data-c="matricula" value="${esc(v.matricula)}" placeholder="ex.: VDTD 03 ou 12-AB-34" aria-label="Matrícula"></td>
    <td><input data-c="tipo" value="${esc(v.tipo)}" list="tiposViatura" aria-label="Tipo" style="width:110px"></td>
    <td class="cap"><input data-c="capacidade" type="number" min="1" value="${v.capacidade}" aria-label="Lugares"></td>
    <td><input data-c="ativa" type="checkbox" ${v.ativa ? "checked" : ""} aria-label="Disponível"></td>
    <td class="dica">${v.habitual_de ? `${v.habitual_de} motorista${v.habitual_de > 1 ? "s" : ""}` : ""}</td>
    <td class="acoes"><button class="mini" data-tirar title="Tirar da lista">✕</button></td></tr>`;
}
function desenharViaturas(lista) {
  $("#tabViaturas").innerHTML = lista.length ? lista.map(linhaViatura).join("") : linhaViatura();
  marcarViaturas(false);
}
function marcarViaturas(sim) {
  viaturasPorGuardar = sim;
  $("#viaturasPorGuardar").textContent = sim ? "Há alterações por guardar." : "";
  $("#btnDesfazerViaturas").disabled = !sim;
}
function lerViaturas() {
  return [...$("#tabViaturas").querySelectorAll("tr")].map((tr) => ({
    id: tr.dataset.id ? Number(tr.dataset.id) : null,
    matricula: tr.querySelector('[data-c="matricula"]').value.trim(),
    tipo: tr.querySelector('[data-c="tipo"]').value.trim() || "VDTD",
    capacidade: Number(tr.querySelector('[data-c="capacidade"]').value),
    ativa: tr.querySelector('[data-c="ativa"]').checked,
  })).filter((v) => v.matricula);
}
async function carregarViaturas() { viaturasGuardadas = await api("/api/viaturas"); desenharViaturas(viaturasGuardadas); atualizarListaMotoristas(); }
$("#tabViaturas").addEventListener("input", () => marcarViaturas(true));
$("#tabViaturas").addEventListener("click", (ev) => {
  if (!ev.target.closest("[data-tirar]")) return;
  const tr = ev.target.closest("tr");
  const nome = tr.querySelector('[data-c="matricula"]').value || "esta viatura";
  if (!confirm(`Tirar ${nome} da lista? Se já foi usada em dias anteriores, fica no histórico como não disponível.`)) return;
  tr.remove(); if (!$("#tabViaturas").children.length) $("#tabViaturas").innerHTML = linhaViatura();
  marcarViaturas(true);
});
$("#btnMaisViatura").onclick = () => {
  $("#tabViaturas").insertAdjacentHTML("beforeend", linhaViatura());
  $("#tabViaturas").lastElementChild.querySelector("input").focus();
};
$("#btnDesfazerViaturas").onclick = () => { desenharViaturas(viaturasGuardadas); mensagem($("#msgViaturas"), ""); };
$("#btnGuardarViaturas").onclick = async () => {
  try {
    viaturasGuardadas = await api("/api/viaturas", json("PUT", { viaturas: lerViaturas() }));
    desenharViaturas(viaturasGuardadas); atualizarListaMotoristas();
    mensagem($("#msgViaturas"), `Viaturas guardadas (${viaturasGuardadas.filter((v) => v.ativa).length} disponíveis).`);
  } catch (e) { mensagem($("#msgViaturas"), e.message, "erro"); }
};

// ---------- abas: #horarios, #viaturas ou a distribuição do dia
const ABAS = { dia: ["#abaDia", "#vistaDia"], horarios: ["#abaHorarios", "#vistaHorarios"], viaturas: ["#abaViaturas", "#vistaViaturas"] };
let abaAtual = "dia";
function abaDoEndereco() { return { "#horarios": "horarios", "#viaturas": "viaturas" }[location.hash] || "dia"; }
function mostrarAba(nome) {
  if (nome === abaAtual) return;
  const aviso = (abaAtual === "horarios" && porGuardar) ? "O horário semanal tem alterações por guardar (ficam guardadas neste browser como rascunho)."
    : (abaAtual === "viaturas" && viaturasPorGuardar) ? "As viaturas têm alterações por guardar." : "";
  if (aviso && !confirm(`${aviso} Sair desta aba?`)) { history.replaceState(null, "", { horarios: "#horarios", viaturas: "#viaturas" }[abaAtual]); return; }
  abaAtual = nome;
  for (const [k, [aba, vista]] of Object.entries(ABAS)) { $(vista).hidden = k !== nome; $(aba).setAttribute("aria-selected", k === nome); }
  if (nome === "horarios") { mensagem($("#msgSemanal"), ""); carregarSemanal().catch((e) => mensagem($("#msgSemanal"), e.message, "erro")); }
  else if (nome === "viaturas") { mensagem($("#msgViaturas"), ""); carregarViaturas().catch((e) => mensagem($("#msgViaturas"), e.message, "erro")); }
  else {
    if (mapa) setTimeout(() => mapa.invalidateSize(), 0);
    carregarTurnos().then(carregarRotas).catch((e) => mensagem($("#msgTurnos"), e.message, "erro"));
  }
}
$("#abaDia").onclick = () => { location.hash = ""; };
$("#abaHorarios").onclick = () => { location.hash = "#horarios"; };
$("#abaViaturas").onclick = () => { location.hash = "#viaturas"; };
window.addEventListener("hashchange", () => mostrarAba(abaDoEndereco()));
window.addEventListener("beforeunload", (ev) => { if (viaturasPorGuardar) { ev.preventDefault(); ev.returnValue = ""; } });
sessao(["central", "administrador"]).then(() => {
  mostrarAba(abaDoEndereco());
  return Promise.all([api("/api/horario-semanal"), api("/api/viaturas")])
    .then(([h, v]) => { if (!semanalGuardado.length) semanalGuardado = h; if (!viaturasGuardadas.length) viaturasGuardadas = v; atualizarListaMotoristas(); });
}).catch(() => {});
