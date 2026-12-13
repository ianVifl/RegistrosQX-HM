// Piezas de UI reutilizadas por las vistas.
import { IC } from "./icons.js";
import { campoFecha } from "./calendario.js";
import { estado, esAdmin } from "./state.js";
import { $, esc, avance, infoEstatus, ESTATUS, CANCELADA, PARTICULAR, SEXO, EDAD_MAX, OPCIONES_DURACION, etiquetaDuracion, ajustarDuracion } from "./utils.js";

export const pill = r => {
  const i = infoEstatus(r);
  return `<span class="pill s-${i.cls}">${i.txt}</span>`;
};
export const asegurada = r => !!r.aseguradora && r.aseguradora !== PARTICULAR;
/** Dashboard: solo si tiene aseguradora o no, sin el nombre. */
export const seg = r => asegurada(r)
  ? `<span class="seg seg-si">Aseguradora</span>`
  : `<span class="seg seg-no">Sin aseguradora</span>`;
/** Registro y Administración: el nombre de la aseguradora o "Particular". */
export const segNombre = r => `<span class="seg ${asegurada(r) ? "seg-si" : "seg-no"}">${esc(r.aseguradora || PARTICULAR)}</span>`;
/** Quién registró la cirugía. */
export const capturista = r => r.capturista
  ? `<div class="cap"><span class="lbl">Capturista</span> ${esc(r.capturista)}</div>` : "";
export const barra = r => r.estatus === "EN PROGRESO"
  ? `<div class="bar" role="progressbar" aria-valuenow="${avance(r)}" aria-valuemin="0" aria-valuemax="100"><i style="width:${avance(r)}%"></i></div>`
  : "";
/** "45 años · Femenino": la línea secundaria debajo del nombre del paciente. */
export const datosPaciente = r => `${r.edad} año${r.edad === 1 ? "" : "s"} · ${SEXO[r.sexo] ?? esc(r.sexo)}`;
/** Diagnóstico y servicios especiales; solo los que tengan texto. */
export const notasClinicas = r => [["Diagnóstico", r.diagnostico], ["Servicios especiales", r.serviciosEspeciales]]
  .filter(([, texto]) => texto)
  .map(([etiqueta, texto]) => `<div class="nota"><div class="lbl">${etiqueta}</div><div>${esc(texto)}</div></div>`).join("");
/** Motivo de una cirugía cancelada; vacío en las demás. */
export const motivo = r => r.motivoCancelacion
  ? `<div class="nota motivo"><div class="lbl">Motivo de cancelación</div><div>${esc(r.motivoCancelacion)}</div></div>` : "";
export const kpi = (n, t) => `<div class="card kpi"><b>${n}</b><span>${t}</span></div>`;
export const vacio = msg => `<div class="empty">${msg}</div>`;

/** `administracion`: incluye las canceladas (el Dashboard nunca las muestra) y nombra "Particular" a las sin aseguradora. */
export const leyenda = ({ administracion = false } = {}) => `<div class="legend">
  <span><b style="background:var(--green)"></b>En progreso</span><span><b style="background:var(--blue)"></b>En espera</span>
  <span><b style="background:var(--gray)"></b>Finalizada</span>${administracion ? `<span><b style="background:var(--red)"></b>Cancelada</span>` : ""}
  <span><b style="background:var(--violet)"></b>${administracion ? "Con aseguradora" : "Aseguradora"}</span>
  <span><b style="background:var(--amber)"></b>${administracion ? "Particular" : "Sin aseguradora"}</span></div>`;

export const pager = etiqueta => `<div class="pager" role="group" aria-label="Paginación">
  <button class="btn sm ic" data-a="pag" data-d="-1" aria-label="Anterior">${IC.izq}</button>
  <span class="pager-t" aria-live="polite">${etiqueta}</span>
  <button class="btn sm ic" data-a="pag" data-d="1" aria-label="Siguiente">${IC.der}</button>
  <button class="btn sm" data-a="pag-hoy">Hoy</button></div>`;

/** Botones PDF/XLSX (XLSX solo para el admin). `datos` son los data-* que leerá la acción "dl" (id, o desde/hasta). */
export const botonesDescarga = (datos, prefijo = "", etiquetaAria = "") => (esAdmin() ? ["pdf", "xlsx"] : ["pdf"]).map(f =>
  `<button class="btn sm" data-a="dl" data-f="${f}" ${Object.entries(datos).map(([k, v]) => `data-${k}="${v}"`).join(" ")}
   aria-label="Descargar ${f.toUpperCase()} ${esc(etiquetaAria)}">${IC.dl}${prefijo}${f.toUpperCase()}</button>`).join("");

/* ---------- Formulario de cirugía (alta y edición) ---------- */
const QUIROFANOS = ["Quirófano 1", "Quirófano 2", "Quirófano 3"];
const OBLIGATORIOS = [
  ["nombrePaciente", "el nombre del paciente"], ["edad", "la edad"], ["sexo", "el sexo"],
  ["procedimiento", "el procedimiento"], ["fechaCirugia", "la fecha y hora"],
];
const BAJA = " (dado de baja)";

/** Lista cerrada: los médicos activos del catálogo, más el que ya tenía la cirugía aunque lo hayan dado de baja.
    Una cirugía anterior al catálogo (sin médico) conserva su cirujano como primera opción. */
function opcionesMedico(r) {
  const medicos = estado.medicos.filter(m => m.activo || m.id === r.medicoId);
  const anterior = r.id && r.medicoId == null;
  const primera = anterior
    ? `<option value="" data-anterior selected>${esc(r.cirujano)} (registro anterior)</option>`
    : `<option value="">${medicos.length ? "Seleccionar" : "Sin médicos: el administrador debe darlos de alta"}</option>`;
  return primera + medicos.map(m => `<option value="${m.id}" ${m.id === r.medicoId ? "selected" : ""}>`
    + `${esc(m.nombre)} · ${esc(m.especialidad)}${m.activo ? "" : BAJA}</option>`).join("");
}

/** Casillas de equipos (selección múltiple): los activos más los que ya tenía la cirugía. */
function casillasEquipos(p, r) {
  const actuales = new Set((r.equipos ?? []).map(e => e.id));
  const equipos = estado.equipos.filter(e => e.activo || actuales.has(e.id));
  const contenido = equipos.length
    ? equipos.map(e => `<label><input type="checkbox" value="${e.id}" ${actuales.has(e.id) ? "checked" : ""}>
        <span>${esc(e.nombre)}${e.activo ? "" : BAJA}</span></label>`).join("")
    : `<span class="mut">No hay equipos en el catálogo.</span>`;
  return `<fieldset class="f ancho equipos"><legend>Equipos</legend><div class="eq-lista" id="${p}eq">${contenido}</div></fieldset>`;
}

const opciones = (lista, actual) => lista.map(x => `<option ${x === actual ? "selected" : ""}>${x}</option>`).join("");

function fechaPorDefecto() {
  const d = new Date();
  d.setMinutes(0, 0, 0);
  d.setHours(d.getHours() + 1);
  const p = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:00`;
}

/** `edicion` agrega el campo Estatus; en el alta no existe (siempre nace "En espera"). */
export function formulario(p, r = {}, { edicion = false, columna = false } = {}) {
  const minutos = ajustarDuracion(r.duracionEstimada);
  const duraciones = OPCIONES_DURACION
    .map(m => `<option value="${m}" ${m === minutos ? "selected" : ""}>${etiquetaDuracion(m)}</option>`).join("");
  const campo = (id, etiqueta, control, para = `${p}${id}`, clase = "", atributos = "") =>
    `<div class="f ${clase}" ${atributos}><label for="${para}">${etiqueta}</label>${control}</div>`;
  const conAseguradora = asegurada(r);
  const tipoPago = `<select id="${p}tp" data-c="tipoPago" data-form="${p}">
    <option value="${PARTICULAR}" ${conAseguradora ? "" : "selected"}>Particular</option>
    <option value="ASEGURADORA" ${conAseguradora ? "selected" : ""}>Aseguradora</option></select>`;
  const sexos = `<option value="">Seleccionar</option>` + Object.entries(SEXO)
    .map(([v, txt]) => `<option value="${v}" ${v === r.sexo ? "selected" : ""}>${txt}</option>`).join("");
  return `<div class="fg ${columna ? "c1" : ""}">
    ${campo("n", "Nombre del paciente", `<input id="${p}n" value="${esc(r.nombrePaciente)}" autocomplete="off">`)}
    ${campo("ed", "Edad", `<input id="${p}ed" type="number" min="0" max="${EDAD_MAX}" step="1" inputmode="numeric" value="${r.edad ?? ""}">`)}
    ${campo("sx", "Sexo", `<select id="${p}sx">${sexos}</select>`)}
    ${campo("p", "Procedimiento", `<input id="${p}p" value="${esc(r.procedimiento)}">`)}
    ${campo("ci", "Cirujano", `<select id="${p}ci">${opcionesMedico(r)}</select>`)}
    ${campo("q", "Quirófano", `<select id="${p}q">${opciones(QUIROFANOS, r.quirofano)}</select>`)}
    ${campo("f", "Fecha y hora", campoFecha(`${p}f`, (r.fechaCirugia || fechaPorDefecto()).slice(0, 16)), `${p}fb`)}
    ${campo("d", "Duración estimada", `<select id="${p}d">${duraciones}</select>`)}
    ${edicion ? campo("e", "Estatus", `<select id="${p}e">${Object.entries(ESTATUS).filter(([v]) => v !== CANCELADA).map(([v, i]) =>
      `<option value="${v}" ${v === r.estatus ? "selected" : ""}>${i.txt}</option>`).join("")}</select>`) : ""}
    ${campo("tp", "Tipo de pago", tipoPago)}
    ${campo("a", "Nombre de la aseguradora", `<input id="${p}a" list="lista-aseguradoras" autocomplete="off" value="${conAseguradora ? esc(r.aseguradora) : ""}">`,
      undefined, "", conAseguradora ? "" : "hidden")}
    ${campo("dx", "Diagnóstico", `<textarea id="${p}dx" rows="3">${esc(r.diagnostico)}</textarea>`, undefined, "ancho")}
    ${campo("se", "Servicios especiales", `<textarea id="${p}se" rows="3">${esc(r.serviciosEspeciales)}</textarea>`, undefined, "ancho")}
    ${casillasEquipos(p, r)}
  </div><datalist id="lista-aseguradoras">${estado.aseguradoras.map(a => `<option value="${esc(a)}">`).join("")}</datalist>`;
}

/** Lee el formulario `p`. Devuelve { datos, error }; `error` es un mensaje en español o null. */
export function leerFormulario(p, edicion) {
  const v = id => $(p + id).value.trim();
  const edad = v("ed");
  const medico = $(p + "ci");
  const datos = {
    nombrePaciente: v("n"), edad: edad === "" ? null : Number(edad), sexo: v("sx"),
    procedimiento: v("p"), medicoId: medico.value ? Number(medico.value) : null, quirofano: v("q"), fechaCirugia: v("f"),
    duracionEstimada: Number(v("d")), aseguradora: v("tp") === PARTICULAR ? PARTICULAR : v("a"),
    diagnostico: v("dx") || null, serviciosEspeciales: v("se") || null,
    equipoIds: [...document.querySelectorAll(`#${p}eq input:checked`)].map(c => Number(c.value)),
  };
  if (edicion) datos.estatus = v("e");
  const falta = OBLIGATORIOS.find(([k]) => datos[k] == null || datos[k] === ""); // edad 0 es válida
  if (falta) return { datos, error: `Falta ${falta[1]}` };
  // Sin médico solo se permite conservar el cirujano de una cirugía anterior al catálogo
  if (datos.medicoId == null && !(edicion && "anterior" in medico.selectedOptions[0].dataset)) {
    return { datos, error: "Falta el cirujano" };
  }
  if (!datos.aseguradora) return { datos, error: "Falta el nombre de la aseguradora" };
  if (!Number.isInteger(datos.edad) || datos.edad < 0 || datos.edad > EDAD_MAX) {
    return { datos, error: `La edad debe ser un número entero entre 0 y ${EDAD_MAX}` };
  }
  return { datos, error: null };
}
