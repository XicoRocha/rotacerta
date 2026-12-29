// Ecrã de entrada (US12/NF03): motorista com nome + PIN; central, direção e administrador com utilizador + palavra-passe.
const parametros = new URLSearchParams(location.search);

function destino(u) {
  const voltar = parametros.get("voltar") || "";
  // só se volta a uma página do próprio RotaCerta (nunca a um endereço de fora)
  const valido = voltar.startsWith("/") && !voltar.startsWith("//") && !voltar.startsWith("/entrar.html");
  const pagina = valido ? voltar.split(/[?#]/)[0] : "";
  const permitidas = { administrador: ["/", "/index.html", "/motorista.html", "/direcao.html", "/contas.html"],
                       central: ["/", "/index.html", "/motorista.html", "/direcao.html"], direcao: ["/direcao.html"], motorista: ["/motorista.html"] };
  return valido && permitidas[u.perfil].includes(pagina) ? voltar : INICIO_DO_PERFIL[u.perfil];
}
function entrou(u) {
  try { localStorage.setItem("rotacerta-eu", JSON.stringify(u)); localStorage.setItem("rotacerta-modo-entrada", u.perfil === "motorista" ? "motorista" : "equipa"); } catch (e) { /* sem armazenamento */ }
  location.replace(destino(u));
}
function mostrarModo(modo) {
  $("#formMotorista").hidden = modo !== "motorista"; $("#formEquipa").hidden = modo === "motorista";
  $("#abaMotorista").setAttribute("aria-selected", modo === "motorista"); $("#abaEquipa").setAttribute("aria-selected", modo !== "motorista");
  mensagem($("#msgEntrar"), "");
  (modo === "motorista" ? $("#emPin") : $("#emUtilizador")).focus();
}
$("#abaMotorista").onclick = () => mostrarModo("motorista");
$("#abaEquipa").onclick = () => mostrarModo("equipa");

$("#formMotorista").onsubmit = async (ev) => {
  ev.preventDefault();
  try { entrou(await api("/api/auth/entrar-motorista", json("POST", { motorista_id: Number($("#emMotorista").value), pin: $("#emPin").value }))); }
  catch (e) { $("#emPin").value = ""; mensagem($("#msgEntrar"), e.message, "erro"); }
};
$("#formEquipa").onsubmit = async (ev) => {
  ev.preventDefault();
  try { entrou(await api("/api/auth/entrar", json("POST", { utilizador: $("#emUtilizador").value, palavra_passe: $("#emPalavraPasse").value }))); }
  catch (e) { $("#emPalavraPasse").value = ""; mensagem($("#msgEntrar"), e.message, "erro"); }
};
$("#formPrimeiraVez").onsubmit = async (ev) => {
  ev.preventDefault();
  if ($("#pvPalavraPasse").value !== $("#pvRepetir").value) return mensagem($("#msgPrimeiraVez"), "As duas palavras-passe não são iguais.", "erro");
  try {
    entrou(await api("/api/auth/primeiro-administrador", json("POST", { nome: $("#pvNome").value, utilizador: $("#pvUtilizador").value, palavra_passe: $("#pvPalavraPasse").value })));
  } catch (e) { mensagem($("#msgPrimeiraVez"), e.message, "erro"); }
};

(async () => {
  try { const u = await api("/api/auth/eu"); return location.replace(destino(u)); } catch (e) { /* ainda não entrou */ }
  let estado;
  try { estado = await api("/api/auth/estado"); }
  catch (e) { $("#cartaoEntrar").hidden = false; return mensagem($("#msgEntrar"), "Sem ligação ao servidor do RotaCerta.", "erro"); }
  if (!estado.ha_contas) { $("#cartaoPrimeiraVez").hidden = false; return $("#pvNome").focus(); }
  $("#cartaoEntrar").hidden = false;
  $("#emMotorista").innerHTML = estado.motoristas.length
    ? estado.motoristas.map((m) => `<option value="${m.motorista_id}">${esc(m.nome)}</option>`).join("")
    : `<option value="">(ainda não há motoristas com conta)</option>`;
  const ultimo = (() => { try { return JSON.parse(localStorage.getItem("rotacerta-eu")); } catch (e) { return null; } })();
  if (ultimo && ultimo.motorista_id) $("#emMotorista").value = ultimo.motorista_id;
  // num telemóvel quem entra é quase sempre o motorista; num PC, a central
  let modo = window.matchMedia("(max-width: 640px)").matches ? "motorista" : "equipa";
  try { modo = localStorage.getItem("rotacerta-modo-entrada") || modo; } catch (e) { /* sem armazenamento */ }
  if ((parametros.get("voltar") || "").startsWith("/motorista.html")) modo = "motorista";
  mostrarModo(modo);
})();
