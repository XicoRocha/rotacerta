// Gestão de contas (US12/NF03): só o administrador.
const NOMES_PERFIL = { administrador: "Administrador", central: "Central", direcao: "Direção", motorista: "Motorista" };
let contas = [];

function quando(iso) { return iso ? new Date(iso.replace(" ", "T")).toLocaleString("pt-PT", { dateStyle: "short", timeStyle: "short" }) : "—"; }

async function carregarContas() {
  contas = await api("/api/contas");
  $("#tabContas").innerHTML = contas.map((c) => {
    const estado = !c.ativo ? `<span class="pilula desativada">desativada</span>`
      : c.bloqueado ? `<span class="pilula baixa" title="Várias tentativas erradas: fica desbloqueada sozinha daqui a minutos, ou defina uma palavra-passe/PIN nova">bloqueada</span>`
      : `<span class="pilula ativa">ativa</span>`;
    const proprio = c.id === eu.id;
    return `<tr><td>${esc(c.nome)}${proprio ? " <small class=\"dica\">(eu)</small>" : ""}</td><td>${c.perfil === "motorista" ? "—" : esc(c.utilizador)}</td>
      <td>${NOMES_PERFIL[c.perfil]}</td><td>${estado}</td><td>${quando(c.ultima_entrada)}</td>
      <td class="acoes"><button class="mini" data-segredo="${c.id}">${c.perfil === "motorista" ? "Novo PIN" : "Nova palavra-passe"}</button>
        ${proprio ? "" : `<button class="mini" data-ativo="${c.id}" data-valor="${!c.ativo}">${c.ativo ? "Desativar" : "Ativar"}</button>`}</td></tr>`;
  }).join("");
}

$("#tabContas").onclick = async (ev) => {
  const b = ev.target.closest("button"); if (!b) return;
  const c = contas.find((x) => x.id === Number(b.dataset.segredo || b.dataset.ativo));
  try {
    if (b.dataset.ativo) {
      const ativar = b.dataset.valor === "true";
      if (!ativar && !confirm(`Desativar a conta de ${c.nome}? Deixa de conseguir entrar (as sessões abertas são fechadas).`)) return;
      await api(`/api/contas/${c.id}`, json("PATCH", { ativo: ativar }));
      mensagem($("#msgContas"), `Conta de ${c.nome} ${ativar ? "ativada" : "desativada"}.`);
    } else {
      pedirSegredo(c);
      return;
    }
    await carregarContas();
  } catch (e) { mensagem($("#msgContas"), e.message, "erro"); }
};

function pedirSegredo(c) {
  const motorista = c.perfil === "motorista";
  let d = $("#dlgSegredo");
  if (!d) {
    document.body.insertAdjacentHTML("beforeend", `<dialog id="dlgSegredo" class="dialogo"><form method="dialog">
      <h2 id="sgTitulo"></h2><label><span id="sgRotulo"></span><input type="password" id="sgNovo" autocomplete="new-password" required></label>
      <div id="msgSegredo"></div>
      <div class="linha"><button class="prim" id="sgGuardar">Guardar</button><button value="cancelar" formnovalidate>Cancelar</button></div></form></dialog>`);
    d = $("#dlgSegredo");
  }
  $("#sgTitulo").textContent = `${motorista ? "Novo PIN" : "Nova palavra-passe"} para ${c.nome}`;
  $("#sgRotulo").textContent = motorista ? "PIN (4 a 6 algarismos)" : "Palavra-passe (pelo menos 8 caracteres)";
  $("#sgNovo").value = ""; $("#sgNovo").inputMode = motorista ? "numeric" : "text"; mensagem($("#msgSegredo"), "");
  $("#sgGuardar").onclick = async (ev) => {
    ev.preventDefault();
    try {
      await api(`/api/contas/${c.id}`, json("PATCH", { segredo: $("#sgNovo").value }));
      d.close(); mensagem($("#msgContas"), `${motorista ? "PIN" : "Palavra-passe"} de ${c.nome} mudado. Diga-lho pessoalmente; as sessões abertas com a antiga foram fechadas.`);
      await carregarContas();
    } catch (e) { mensagem($("#msgSegredo"), e.message, "erro"); }
  };
  d.showModal();
}

function ajustarFormulario() {
  const motorista = $("#ncPerfil").value === "motorista";
  $("#lblUtilizador").hidden = motorista; $("#ncUtilizador").required = !motorista;
  $("#lblSegredo").textContent = motorista ? "PIN (4 a 6 algarismos)" : "Palavra-passe (pelo menos 8 caracteres)";
  $("#ncSegredo").inputMode = motorista ? "numeric" : "text";
  $("#dicaMotorista").hidden = !motorista;
  $("#ncNome").setAttribute("list", motorista ? "listaMotoristas" : "");
}
$("#ncPerfil").onchange = ajustarFormulario;
$("#formConta").onsubmit = async (ev) => {
  ev.preventDefault();
  try {
    const c = await api("/api/contas", json("POST", { perfil: $("#ncPerfil").value, nome: $("#ncNome").value,
      utilizador: $("#ncUtilizador").value || null, segredo: $("#ncSegredo").value }));
    mensagem($("#msgNova"), `Conta criada: ${c.nome} (${NOMES_PERFIL[c.perfil]}).`);
    $("#ncNome").value = ""; $("#ncUtilizador").value = ""; $("#ncSegredo").value = "";
    await carregarContas();
  } catch (e) { mensagem($("#msgNova"), e.message, "erro"); }
};

sessao(["administrador"]).then(async () => {
  ajustarFormulario();
  const [motoristas] = await Promise.all([api("/api/motoristas"), carregarContas()]);
  const comConta = new Set(contas.filter((c) => c.motorista_id).map((c) => c.motorista_id));
  $("#listaMotoristas").innerHTML = motoristas.filter((m) => !comConta.has(m.id)).map((m) => `<option value="${esc(m.nome)}">`).join("");
}).catch((e) => mensagem($("#msgContas"), e.message, "erro"));
