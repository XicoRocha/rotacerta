const NOME_FONTE = { decimal_pdf: "PDF Decimal", rotacerta: "RotaCerta", sgtd: "SGTD", decimal: "Decimal" };
// Ecrã da central: importar → horários → moradas → distribuir → ajustar, aprovar e enviar
const mapa = criarMapa("mapa");
const camada = mapa ? L.layerGroup().addTo(mapa) : null;
let listagemAtual = null, dataAtual = null, rotasAtuais = [], rotaAtual = null;

// ---------- 1. importar (US01, US02)
async function carregarListagens(selecionar) {
  const ls = await api("/api/listagens");
  $("#listagem").innerHTML = ls.map((l) => `<option value="${l.id}">#${l.id} · ${NOME_FONTE[l.fonte] || l.fonte} · ${l.data} · ${l.n_servicos} serviços</option>`).join("");
  if (!ls.length) return;
  $("#listagem").value = selecionar || ls[0].id;
  await escolherListagem();
}
async function escolherListagem() {
  listagemAtual = Number($("#listagem").value);
  const l = await api(`/api/listagens/${listagemAtual}`);
  dataAtual = l.data;
  $("#passo1").classList.add("feito");
  await Promise.all([carregarTurnos(), carregarPontos(), carregarRotas()]);
}
async function importar(exemplo, substituir = false) {
  try {
    let r;
    if (exemplo) {
      r = await api(`/api/listagens/exemplo?fonte=${exemplo}`, { method: "POST" });
    } else {
      const f = $("#ficheiro").files[0];
      if (!f) return mensagem($("#msgImportar"), "Escolha primeiro o ficheiro da listagem (CSV ou PDF).", "aviso");
      const fd = new FormData();
      fd.append("ficheiro", f);
      if (substituir) fd.append("substituir", "true");
      r = await api("/api/listagens", { method: "POST", body: fd });
    }
    const avisos = (r.avisos || []).length
      ? `\nAtenção (${r.avisos.length}):\n` + r.avisos.map((a) => "• " + a).join("\n") : "";
    mensagem($("#msgImportar"), r.duplicada ? `Este ficheiro já tinha sido importado (listagem #${r.id}). Nada foi duplicado.${exemplo ? "" : " Para o ler outra vez (as moradas confirmadas e os turnos ficam), carregue em «Importar de novo»."}`
      : `Importados ${r.n_servicos} serviços (${r.n_pernas} viagens de ida e retorno). Moradas por confirmar: ${r.moradas_por_confirmar}.${avisos}`,
      r.duplicada ? "aviso" : r.avisos && r.avisos.length ? "aviso" : "ok");
    $("#btnReimportar").hidden = !(r.duplicada && !exemplo);
    await carregarListagens(r.id);
  } catch (e) { mensagem($("#msgImportar"), e.message, "erro"); }
}
$("#btnReimportar").onclick = () => {
  if (confirm("Importar de novo este ficheiro? As rotas propostas desta listagem são refeitas; as moradas confirmadas e os turnos ficam.")) {
    $("#btnReimportar").hidden = true; importar(false, true);
  }
};
$("#btnImportar").onclick = () => importar(false);
$("#btnExemplo").onclick = () => importar("rotacerta");
$("#btnExemploPdf").onclick = () => importar("pdf");
$("#listagem").onchange = escolherListagem;

// ---------- 2. horários do dia (US04; vêm do horário semanal, US19)
const NOMES_DIA = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
function diaDaSemana(iso) { const [y, m, d] = iso.split("-").map(Number); const dt = new Date(y, m - 1, d); return `${NOMES_DIA[dt.getDay()]}, ${String(d).padStart(2, "0")}/${String(m).padStart(2, "0")}`; }
let turnosDoDia = [], turnoEmEdicao = null;
function acabarEdicao() {
  turnoEmEdicao = null; $("#btnCancelarEdicao").hidden = true; $("#btnTurno").textContent = "Guardar só para este dia";
}
async function carregarTurnos() {
  if (!dataAtual) return;
  const [ts, folgas] = await Promise.all([api(`/api/turnos?data=${dataAtual}`), api(`/api/turnos/folgas?data=${dataAtual}`)]);
  turnosDoDia = ts; acabarEdicao();
  $("#diaSemana").textContent = diaDaSemana(dataAtual);
  $("#tabTurnos").innerHTML = ts.length ? ts.map((t) => {
    const soHoje = t.origem === "dia"
      ? `<span class="pilula sohoje" title="${t.horario_semanal ? `Mudado só para este dia. Horário semanal: ${t.horario_semanal}` : "Acrescentado só para este dia"}">só hoje</span>` : "";
    const repor = t.origem === "dia" && t.horario_semanal
      ? `<button class="mini" title="Voltar ao horário semanal (${t.horario_semanal})" data-repor="${t.motorista_id}">↺</button>` : "";
    const viatura = t.viatura ? esc(t.viatura) : `<span class="pilula nenhuma" title="Não há viatura disponível livre a esta hora: escolha uma com ✎ ou acrescente na aba Viaturas">sem viatura</span>`;
    return `<tr><td>${esc(t.motorista)}${soHoje}</td><td>${viatura}</td><td class="num">${t.capacidade ?? ""}</td><td>${t.inicio}–${t.fim}</td>
      <td class="acoes"><button class="mini" title="Mudar só neste dia" data-editar="${t.id}">✎</button>${repor}<button class="mini" title="Tirar deste dia (folga)" data-apagar-turno="${t.id}" data-nome="${esc(t.motorista)}">✕</button></td></tr>`;
  }).join("")
    : `<tr><td colspan="5" class="dica">Ainda não há horários para ${dataAtual}. Preencha o <a href="#horarios">horário semanal</a> ou acrescente aqui um motorista só para este dia.</td></tr>`;
  $("#folgas").innerHTML = folgas.length ? `<div class="folgas">De folga neste dia: ${folgas.map((f) =>
    `${esc(f.motorista)} <small>(semanal ${f.horario_semanal || "—"})</small><button class="mini" data-repor="${f.motorista_id}">Repor</button>`).join(" · ")}</div>` : "";
  $("#passo2").classList.toggle("feito", ts.length > 0);
}
async function reporSemanal(motoristaId) {
  try {
    await api("/api/turnos/repor", json("POST", { data: dataAtual, motorista_id: Number(motoristaId) }));
    mensagem($("#msgTurnos"), "Voltou ao horário semanal neste dia.");
    await carregarTurnos(); await carregarRotas();
  } catch (e) { mensagem($("#msgTurnos"), e.message, "erro"); }
}
$("#passo2").addEventListener("click", async (ev) => {
  const r = ev.target.closest("[data-repor]");
  if (r) return reporSemanal(r.dataset.repor);
  const e = ev.target.closest("[data-editar]");
  if (e) {
    const t = turnosDoDia.find((x) => x.id === Number(e.dataset.editar));
    $("#tMotorista").value = t.motorista; $("#tViatura").value = t.viatura || ""; $("#tCap").value = t.capacidade || "";
    $("#tInicio").value = t.inicio; $("#tFim").value = t.fim; $("#tInicio").focus();
    turnoEmEdicao = t.id; $("#btnCancelarEdicao").hidden = false; $("#btnTurno").textContent = `Guardar ${t.motorista} ${t.inicio}–${t.fim} só neste dia`;
    return mensagem($("#msgTurnos"), `Mude as horas ou a viatura de ${t.motorista} (${t.inicio}–${t.fim}) e carregue em «Guardar». Para acrescentar outro período, cancele e preencha as horas novas.`, "aviso");
  }
  const b = ev.target.closest("[data-apagar-turno]");
  if (!b || !confirm(`Tirar ${b.dataset.nome} deste dia (${diaDaSemana(dataAtual)})? O horário semanal não muda.`)) return;
  try {
    const res = await api(`/api/turnos/${b.dataset.apagarTurno}`, { method: "DELETE" });
    mensagem($("#msgTurnos"), (res.folga ? `${b.dataset.nome} fica de folga neste dia.` : "Turno apagado.") +
      (res.rotas_removidas ? " A rota proposta deste motorista foi removida: distribua de novo." : ""), res.rotas_removidas ? "aviso" : "ok");
    await carregarTurnos(); await carregarRotas();
  } catch (err) { mensagem($("#msgTurnos"), err.message, "erro"); }
});
$("#btnTurno").onclick = async () => {
  try {
    await api("/api/turnos", json("POST", { data: dataAtual, motorista: $("#tMotorista").value, viatura: $("#tViatura").value || null,
      capacidade: $("#tCap").value ? Number($("#tCap").value) : null, inicio: $("#tInicio").value, fim: $("#tFim").value, turno_id: turnoEmEdicao }));
    acabarEdicao();
    mensagem($("#msgTurnos"), "Turno guardado só para este dia.");
    await carregarTurnos(); await carregarRotas();
  } catch (e) { mensagem($("#msgTurnos"), e.message, "erro"); }
};
$("#btnCancelarEdicao").onclick = () => { acabarEdicao(); mensagem($("#msgTurnos"), ""); };
$("#tViatura").addEventListener("change", () => {   // lugares da viatura escolhida da lista
  const v = (typeof viaturasGuardadas !== "undefined" ? viaturasGuardadas : []).find((x) => x.matricula.toLowerCase() === $("#tViatura").value.trim().toLowerCase());
  if (v) $("#tCap").value = v.capacidade;
});
$("#btnTurnosExemplo").onclick = async () => {
  try { const r = await api("/api/turnos/exemplo", { method: "POST" }); mensagem($("#msgTurnos"), `${r.turnos_importados} turnos importados.`); await carregarTurnos(); }
  catch (e) { mensagem($("#msgTurnos"), e.message, "erro"); }
};

// ---------- 3. moradas (US06)
let pinoEdicao = null;
async function carregarPontos() {
  const ps = await api(`/api/listagens/${listagemAtual}/pontos`);
  $("#passo3").classList.toggle("feito", ps.length === 0);
  $("#tabPontos").innerHTML = ps.length ? "" : `<tr><td class="dica">Todas as moradas estão confirmadas.</td></tr>`;
  ps.forEach((p) => {
    const tr = document.createElement("tr");
    tr.className = "clicavel";
    const nv = p.n_viagens > 1 ? ` <span class="dica">· ${p.n_viagens} viagens</span>` : "";
    const sug = p.sugestao_id ? `<div class="sugestao">É a mesma que <b>${esc(p.sugestao_nome)}</b>?
      <button class="mini teal" data-mesma="${p.id}">Sim, é a mesma</button></div>` : "";
    tr.innerHTML = `<td>${esc(p.nome)}${nv}${sug}</td><td><span class="pilula ${p.sugestao_id ? "baixa" : p.confianca}">${p.sugestao_id ? "parecida" : p.confianca === "nenhuma" ? "sem localização" : "confiança baixa"}</span></td>`;
    const bm = tr.querySelector("[data-mesma]");
    if (bm) bm.onclick = async (ev) => {
      ev.stopPropagation();
      try {
        await api(`/api/pontos/${p.id}/mesma`, { method: "POST" });
        mensagem($("#msgPontos"), `Juntada a ${p.sugestao_nome}. Esta escrita passa a ser reconhecida sozinha.`);
        await carregarPontos();
      } catch (e) { mensagem($("#msgPontos"), e.message, "erro"); }
    };
    const td = document.createElement("td");
    td.style.whiteSpace = "nowrap";
    const bp = document.createElement("button");
    bp.className = "mini"; bp.textContent = "Procurar"; bp.title = "Procurar a morada no OpenStreetMap (só a morada, sem o nome do utente)";
    const b = document.createElement("button");
    b.className = "mini prim"; b.textContent = "Confirmar"; b.disabled = true;
    b.title = "Arraste o pino para a porta (ou use Procurar) antes de confirmar";
    td.append(bp, " ", b); tr.appendChild(td);
    const colocarPino = (lat, lon, aproximado) => {
      camada.clearLayers();
      const cor = aproximado ? "#e0a100" : "#0f9d8f";
      pinoEdicao = L.marker([lat, lon], { draggable: true, icon: L.divIcon({ className: "", html: `<div class="pino" style="background:${cor}">${aproximado ? "?" : "✓"}</div>`, iconSize: [26, 26] }) })
        .bindTooltip(aproximado ? `${p.nome} — posição aproximada: arraste o pino para a porta` : p.nome, { permanent: true, direction: "top", offset: [0, -14] }).addTo(camada);
      pinoEdicao.on("dragend", () => { b.disabled = false; });
      b.disabled = aproximado;
      mapa.setView([lat, lon], 17);
    };
    tr.onclick = (ev) => {
      if (ev.target === b || ev.target === bp || ev.target === bm) return;
      document.querySelectorAll("#tabPontos tr").forEach((x) => x.classList.remove("sel"));
      document.querySelectorAll("#tabPontos button.prim").forEach((x) => (x.disabled = true));
      tr.classList.add("sel");
      if (!mapa) return mensagem($("#msgPontos"), "O mapa não carregou: verifique a ligação à internet.", "aviso");
      colocarPino(p.lat ?? 41.0961, p.lon ?? -8.6376, true);
      if (p.sugestao_id && p.sugestao_lat != null) {
        L.marker([p.sugestao_lat, p.sugestao_lon], { icon: L.divIcon({ className: "", html: '<div class="pino" style="background:#0f9d8f">✓</div>', iconSize: [26, 26] }) })
          .bindTooltip(`Já confirmada: ${p.sugestao_nome}`, { permanent: true, direction: "bottom", offset: [0, 14] }).addTo(camada);
        mapa.fitBounds([[p.lat ?? p.sugestao_lat, p.lon ?? p.sugestao_lon], [p.sugestao_lat, p.sugestao_lon]], { padding: [60, 60], maxZoom: 17 });
        return mensagem($("#msgPontos"), "Parecida com uma casa já confirmada (pino verde). Se for a mesma, carregue em «Sim, é a mesma»; se não, ponha o pino amarelo na porta certa.", "aviso");
      }
      mensagem($("#msgPontos"), "Posição aproximada (centro da freguesia). Arraste o pino para a porta certa, ou carregue em Procurar.", "aviso");
    };
    bp.onclick = async () => {
      tr.onclick({ target: tr });
      try {
        // pesquisa com a morada estruturada (rua + porta + código postal), sem andar nem nome do utente
        const pr = p.procura || { rua: p.nome };
        const base = "https://nominatim.openstreetmap.org/search?format=json&limit=1&countrycodes=pt";
        let res = [];
        if (pr.codigo_postal) {
          res = await fetch(`${base}&street=${encodeURIComponent(pr.rua)}&postalcode=${encodeURIComponent(pr.codigo_postal)}`).then((r) => r.json());
        }
        if (!res.length) {
          const q = encodeURIComponent([pr.rua, pr.freguesia, "Vila Nova de Gaia"].filter(Boolean).join(", "));
          res = await fetch(`${base}&q=${q}`).then((r) => r.json());
        }
        if (!res.length) return mensagem($("#msgPontos"), "Não encontrei esta morada no mapa. Arraste o pino à mão.", "aviso");
        colocarPino(+res[0].lat, +res[0].lon, false);
        mensagem($("#msgPontos"), `Encontrado: ${res[0].display_name}. Verifique no mapa e confirme (pode ajustar o pino).`);
      } catch (e) { mensagem($("#msgPontos"), "Sem ligação ao serviço de pesquisa. Arraste o pino à mão.", "aviso"); }
    };
    b.onclick = async () => {
      if (!pinoEdicao) return mensagem($("#msgPontos"), "Clique primeiro na morada e posicione o pino no mapa.", "aviso");
      const { lat, lng } = pinoEdicao.getLatLng();
      try {
        await api(`/api/pontos/${p.id}`, json("PATCH", { lat, lon: lng }));
        mensagem($("#msgPontos"), `Morada confirmada: ${p.nome}. Não voltará a ser pedida.`);
        pinoEdicao = null; camada.clearLayers();
        await carregarPontos();
      } catch (e) { mensagem($("#msgPontos"), e.message, "erro"); }
    };
    $("#tabPontos").appendChild(tr);
  });
}

// ---------- 4. distribuição (US05, US07)
async function carregarRotas() {
  const r = await api(`/api/listagens/${listagemAtual}/rotas`);
  mostrarRotas(r.rotas, r.por_atribuir);
}
function mostrarRotas(rotas, porAtribuir) {
  rotasAtuais = rotas;
  $("#passo4").classList.toggle("feito", rotas.length > 0);
  $("#tabRotas").innerHTML = "";
  rotas.forEach((r) => {
    const tr = document.createElement("tr");
    tr.className = "clicavel" + (rotaAtual && rotaAtual.id === r.id ? " sel" : "");
    tr.innerHTML = `<td>${r.motorista}</td><td>${r.inicio}–${r.fim}</td><td class="num">${r.n_viagens}</td><td class="num">${minutosParaHoras(r.minutos_trabalho)}</td><td class="num">${r.km}</td><td><span class="pilula ${r.estado}">${r.estado}</span></td>`;
    tr.onclick = () => abrirRota(r.id);
    $("#tabRotas").appendChild(tr);
  });
  $("#porAtribuir").innerHTML = porAtribuir.length ? `<div class="msg aviso"><b>Por atribuir (${porAtribuir.length}):</b><br>${porAtribuir.map((p) => `${p.utente_ref} (${p.tipo}, ${p.origem} → ${p.destino}): ${p.motivo}`).join("<br>")}</div>` : "";
}
$("#btnDistribuir").onclick = async () => {
  $("#btnDistribuir").disabled = true; $("#estadoDist").textContent = "A calcular… (num dia grande pode demorar até 45 s)";
  try {
    const r = await api(`/api/listagens/${listagemAtual}/distribuir`, json("POST", {}));
    mostrarRotas(r.rotas, r.por_atribuir);
    mensagem($("#msgDist"), `Distribuição feita. Maior diferença entre o trabalho de um motorista e a sua parte justa (proporcional às horas de turno): ${r.desequilibrio_min} min (limite ${r.limite_min} min).` + (r.dentro_do_limite ? "" : " Os horários das consultas não deixam equilibrar mais: veja quem tem trabalho a mais e troque serviços."), r.dentro_do_limite ? "ok" : "aviso");
    if (r.rotas.length) abrirRota(r.rotas[0].id);
  } catch (e) { mensagem($("#msgDist"), e.message, "erro"); }
  $("#btnDistribuir").disabled = false; $("#estadoDist").textContent = "";
};

// ---------- 5. rota, ajustes (US10), aprovar e enviar (US11)
async function abrirRota(id, avisos) {
  rotaAtual = await api(`/api/rotas/${id}`);
  $("#passo5").hidden = false;
  $("#rotaNome").textContent = `${rotaAtual.motorista} · ${rotaAtual.viatura}`;
  $("#kServ").textContent = rotaAtual.paragens.length / 2;
  $("#kTrab").textContent = minutosParaHoras(rotaAtual.minutos_trabalho);
  $("#kKm").textContent = rotaAtual.km;
  listaParagens($("#listaParagens"), rotaAtual, (caixa, p, i) => {
    const sobe = Object.assign(document.createElement("button"), { className: "mini", textContent: "▲", title: "Subir" });
    const desce = Object.assign(document.createElement("button"), { className: "mini", textContent: "▼", title: "Descer" });
    sobe.onclick = () => mover(i, -1); desce.onclick = () => mover(i, 1);
    sobe.disabled = i === 0; desce.disabled = i === rotaAtual.paragens.length - 1;
    caixa.append(sobe, desce);
    if (p.acao === "recolha") {
      const sel = document.createElement("select");
      sel.className = "mini"; sel.title = "Passar para outro motorista";
      sel.innerHTML = `<option value="">⇄</option>` + rotasAtuais.filter((r) => r.id !== rotaAtual.id).map((r) => `<option value="${r.turno_id}">${r.motorista}</option>`).join("");
      sel.onchange = () => sel.value && trocar(p.perna_id, Number(sel.value));
      caixa.appendChild(sel);
    }
  });
  mensagem($("#msgRota"), avisos && avisos.length ? "Atenção: " + avisos.join("; ") : "", "aviso");
  $("#ligacoes").innerHTML = "";
  desenharRota(mapa, camada, rotaAtual);
  document.querySelectorAll("#tabRotas tr").forEach((tr, k) => tr.classList.toggle("sel", rotasAtuais[k] && rotasAtuais[k].id === id));
}
async function mover(i, d) {
  const ids = rotaAtual.paragens.map((p) => p.id);
  [ids[i], ids[i + d]] = [ids[i + d], ids[i]];
  try {
    const r = await api(`/api/rotas/${rotaAtual.id}`, json("PATCH", { paragens: ids }));
    await carregarRotas(); await abrirRota(r.id, r.avisos);
  } catch (e) { mensagem($("#msgRota"), e.message, "erro"); }
}
async function trocar(pernaId, turnoId) {
  try {
    const r = await api(`/api/pernas/${pernaId}`, json("PATCH", { turno_id: turnoId }));
    mostrarRotas(r.rotas, r.por_atribuir);
    await abrirRota(rotaAtual.id);
    mensagem($("#msgRota"), "Serviço passado para o outro motorista; as duas rotas foram reordenadas.");
  } catch (e) { mensagem($("#msgRota"), e.message, "erro"); await abrirRota(rotaAtual.id); }
}
$("#btnAprovar").onclick = async () => {
  await api(`/api/rotas/${rotaAtual.id}`, json("PATCH", { estado: "aprovada" }));
  await carregarRotas(); await abrirRota(rotaAtual.id);
  mensagem($("#msgRota"), "Rota aprovada.");
};
let enderecoPublico;
$("#ligacoes").addEventListener("click", async (ev) => {
  if (ev.target.id !== "btnCopiarLigacao") return;
  const url = $("#ligacoes a").href;
  try { await navigator.clipboard.writeText(url); ev.target.textContent = "Copiada ✓"; }
  catch (e) { ev.target.textContent = "Selecione e copie"; }
});
$("#btnEnviar").onclick = async () => {
  try {
    const r = await api(`/api/rotas/${rotaAtual.id}/ligacao`, { method: "POST" });
    await carregarRotas(); await abrirRota(rotaAtual.id);
    // o endereço do servidor na rede (iniciar_servidor.bat), para a ligação abrir no telemóvel do motorista
    if (enderecoPublico === undefined) {
      try { enderecoPublico = (await api("/api/auth/estado")).endereco_publico; } catch (e) { enderecoPublico = null; }
    }
    const base = enderecoPublico || location.origin;
    const urlLista = base + r.url_lista;
    const soNestePC = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:|\/|$)/.test(base);
    $("#ligacoes").innerHTML = `<div class="msg ok">Ligação pronta para ${r.motorista}:<br>
      <a href="${urlLista}" target="_blank">${urlLista}</a> <button class="mini" id="btnCopiarLigacao">Copiar</button><br>
      ${soNestePC ? `<b>Atenção:</b> esta ligação só abre neste computador. Para abrir no telemóvel do motorista, arranque o RotaCerta com <b>iniciar_servidor.bat</b>.<br>` : ""}
      Navegação direta: ${r.ligacoes_navegacao.map((u, k) => `<a href="${u}" target="_blank">troço ${k + 1}</a>`).join(" · ")}</div>`;
  } catch (e) { mensagem($("#msgRota"), e.message, "erro"); }
};

sessao(["central", "administrador"]).then(() => carregarListagens()).catch((e) => mensagem($("#msgImportar"), e.message, "erro"));
