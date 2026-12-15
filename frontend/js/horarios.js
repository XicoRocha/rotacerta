// Aba «Horários semanais» da central (US19): o horário de cada motorista para cada dia da semana.
// Serve para todos os dias; o que muda só num dia faz-se no passo 2 da distribuição do dia.
const DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];
const RE_INTERVALO = /^\s*(\d{1,2})(?:[:h.](\d{2}))?\s*h?\s*(?:-|–|—|a|às|as|até)\s*(\d{1,2})(?:[:h.](\d{2}))?\s*h?\s*$/i;
let semanalGuardado = [], porGuardar = false;

function minutosDoIntervalo(texto) {
  const t = (texto || "").trim();
  if (!t || /^(folga|f|-|–)$/i.test(t)) return 0;
  const m = RE_INTERVALO.exec(t);
  if (!m) return null;
  const i = Number(m[1]) * 60 + Number(m[2] || 0), f = Number(m[3]) * 60 + Number(m[4] || 0);
  return m[1] > 23 || m[3] > 24 || f <= i ? null : f - i;
}

function linhaSemanal(m = { motorista: "", viatura: "", capacidade: 4, dias: ["", "", "", "", "", "", ""] }) {
  return `<tr>
    <td><input data-c="motorista" value="${esc(m.motorista)}" placeholder="Nome" aria-label="Motorista"></td>
    <td><input data-c="viatura" value="${esc(m.viatura)}" placeholder="VDTD 01" aria-label="Viatura habitual"></td>
    <td class="cap"><input data-c="capacidade" type="number" min="1" value="${m.capacidade}" aria-label="Lugares"></td>
    ${m.dias.map((d, k) => `<td class="dia"><input data-dia="${k}" value="${esc(d)}" placeholder="folga" aria-label="${DIAS[k]}"></td>`).join("")}
    <td class="num horas"></td>
    <td class="acoes"><button class="mini" data-copiar title="Copiar o horário de segunda para terça a sexta">Seg → úteis</button>
      <button class="mini" data-tirar title="Tirar do horário semanal">✕</button></td></tr>`;
}

function atualizarLinha(tr) {
  let total = 0, ok = true;
  tr.querySelectorAll("[data-dia]").forEach((inp) => {
    const m = minutosDoIntervalo(inp.value);
    inp.classList.toggle("invalido", m === null);
    inp.title = m === null ? "Escreva por exemplo 07:00-15:00, ou deixe vazio para folga" : "";
    if (m === null) ok = false; else total += m;
  });
  tr.querySelector(".horas").textContent = ok ? minutosParaHoras(total) : "?";
}

function desenharSemanal(lista) {
  $("#tabSemanal").innerHTML = lista.length ? lista.map((m) => linhaSemanal(m)).join("") : linhaSemanal();
  $("#tabSemanal").querySelectorAll("tr").forEach(atualizarLinha);
  marcarPorGuardar(false);
}

function marcarPorGuardar(sim) {
  porGuardar = sim;
  $("#porGuardar").textContent = sim ? "Há alterações por guardar." : "";
  $("#btnDesfazerSemanal").disabled = !sim;
}

function lerSemanal() {
  return [...$("#tabSemanal").querySelectorAll("tr")].map((tr) => ({
    motorista: tr.querySelector('[data-c="motorista"]').value.trim(),
    viatura: tr.querySelector('[data-c="viatura"]').value.trim(),
    capacidade: Number(tr.querySelector('[data-c="capacidade"]').value),
    dias: [...tr.querySelectorAll("[data-dia]")].map((i) => i.value.trim()),
  })).filter((m) => m.motorista || m.viatura || m.dias.some(Boolean));
}

async function carregarSemanal() {
  semanalGuardado = await api("/api/horario-semanal");
  desenharSemanal(semanalGuardado);
  $("#listaMotoristas").innerHTML = semanalGuardado.map((m) => `<option value="${esc(m.motorista)}">`).join("");
}

function resultadoGuardado(r) {
  const dias = r.dias_atualizados.length ? ` Dias já preparados que foram atualizados: ${r.dias_atualizados.join(", ")}.` : "";
  mensagem($("#msgSemanal"), `Horário semanal guardado (${r.motoristas} motoristas). Vale para todos os dias a partir de agora.${dias}`);
}

$("#tabSemanal").addEventListener("input", (ev) => { atualizarLinha(ev.target.closest("tr")); marcarPorGuardar(true); });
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
$("#btnDesfazerSemanal").onclick = () => { desenharSemanal(semanalGuardado); mensagem($("#msgSemanal"), ""); };
$("#btnGuardarSemanal").onclick = async () => {
  try {
    const r = await api("/api/horario-semanal", json("PUT", { motoristas: lerSemanal() }));
    await carregarSemanal(); resultadoGuardado(r);
  } catch (e) { mensagem($("#msgSemanal"), e.message, "erro"); }
};
$("#btnImportarSemanal").onclick = async () => {
  const f = $("#ficheiroSemanal").files[0];
  if (!f) return mensagem($("#msgSemanal"), "Escolha primeiro o ficheiro CSV.", "aviso");
  if (!confirm("Importar substitui o horário semanal inteiro. Continuar?")) return;
  const fd = new FormData(); fd.append("ficheiro", f);
  try { const r = await api("/api/horario-semanal/importar", { method: "POST", body: fd }); await carregarSemanal(); resultadoGuardado(r); }
  catch (e) { mensagem($("#msgSemanal"), e.message, "erro"); }
};
$("#btnSemanalExemplo").onclick = async () => {
  if (semanalGuardado.length && !confirm("Substituir o horário semanal pelo de exemplo (Motoristas A a E)?")) return;
  try { const r = await api("/api/horario-semanal/exemplo", { method: "POST" }); await carregarSemanal(); resultadoGuardado(r); }
  catch (e) { mensagem($("#msgSemanal"), e.message, "erro"); }
};

// ---------- abas
function mostrarAba(nome) {
  const horarios = nome === "horarios";
  if (horarios && !$("#vistaHorarios").hidden) return;
  if (!horarios && porGuardar && !confirm("O horário semanal tem alterações por guardar. Sair sem guardar?")) {
    history.replaceState(null, "", "#horarios"); return;
  }
  $("#vistaHorarios").hidden = !horarios; $("#vistaDia").hidden = horarios;
  $("#abaHorarios").setAttribute("aria-selected", horarios); $("#abaDia").setAttribute("aria-selected", !horarios);
  if (horarios) { mensagem($("#msgSemanal"), ""); carregarSemanal().catch((e) => mensagem($("#msgSemanal"), e.message, "erro")); }
  else {
    if (porGuardar) desenharSemanal(semanalGuardado);
    if (mapa) setTimeout(() => mapa.invalidateSize(), 0);
    carregarTurnos().then(carregarRotas).catch((e) => mensagem($("#msgTurnos"), e.message, "erro"));
  }
}
$("#abaDia").onclick = () => { if (location.hash === "#horarios") location.hash = ""; };
$("#abaHorarios").onclick = () => { location.hash = "#horarios"; };
window.addEventListener("hashchange", () => mostrarAba(location.hash === "#horarios" ? "horarios" : "dia"));
window.addEventListener("beforeunload", (ev) => { if (porGuardar) { ev.preventDefault(); ev.returnValue = ""; } });
if (location.hash === "#horarios") mostrarAba("horarios");
api("/api/horario-semanal").then((l) => { semanalGuardado = l; $("#listaMotoristas").innerHTML = l.map((m) => `<option value="${esc(m.motorista)}">`).join(""); }).catch(() => {});
