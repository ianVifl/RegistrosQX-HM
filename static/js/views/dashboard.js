import { estado, diaDash } from "../state.js";
import { IC } from "../icons.js";
import { esc, hm, inicio, fin, durCorta, nombreDia, porHora, infoEstatus, FINALIZADA } from "../utils.js";
import { pill, seg, barra, kpi, leyenda, pager, vacio, datosPaciente, notasClinicas, capturista } from "../components.js";

const MAX = 6;
const ORDEN = { "EN PROGRESO": 0, PROGRAMADA: 1 }; // primero las que están en quirófano, luego las que esperan
const SIN_CIRUGIAS = vacio("No hay cirugías en espera ni en progreso para este día.");

/** Finalizada hace menos de la permanencia configurada. Las anteriores a esta versión no tienen hora y no se muestran. */
const reciente = r => r.estatus === FINALIZADA && r.finalizadaEn
  && Date.now() < new Date(r.finalizadaEn).getTime() + estado.permanencia * 60000;

/** En progreso y en espera (por hora), hasta MAX. Las finalizadas recientes solo ocupan los lugares que sobren. */
function pendientes() {
  const todas = estado.datos.filter(r => r.estatus in ORDEN).sort((a, b) => ORDEN[a.estatus] - ORDEN[b.estatus] || porHora(a, b));
  const enProgreso = todas.filter(r => r.estatus === "EN PROGRESO").length;
  const activas = todas.slice(0, MAX);
  const finalizadas = estado.datos.filter(reciente)
    .sort((a, b) => new Date(b.finalizadaEn) - new Date(a.finalizadaEn)) // la más reciente primero
    .slice(0, MAX - activas.length);
  return { lista: [...activas, ...finalizadas], activas, finalizadas, extra: Math.max(0, todas.length - MAX), total: todas.length, enProgreso };
}
const masIndicador = n => n ? `<div class="more" aria-live="polite">+${n} cirugía${n > 1 ? "s" : ""} más</div>` : "";

const tarjeta = r => `<article class="card cA c-${infoEstatus(r).cls}">
  <div class="top"><span class="t-q">${esc(r.quirofano)}</span>${pill(r)}</div>
  <div class="time">${hm(inicio(r))} <small>a ${hm(fin(r))} (${durCorta(r.duracionEstimada)})</small></div>${barra(r)}
  <div><div class="lbl">Procedimiento</div><div class="big">${esc(r.procedimiento)}</div></div>
  <div><div class="lbl">Paciente</div><b>${esc(r.nombrePaciente)}</b><div class="mut">${datosPaciente(r)}</div></div>${notasClinicas(r)}
  <div class="foot"><div><div class="lbl">Cirujano</div><b>${esc(r.cirujano)}</b>${capturista(r)}</div>${seg(r)}</div></article>`;

const fila = r => `<article class="card rB c-${infoEstatus(r).cls}">
  <div class="big">${hm(inicio(r))}<div class="lbl" style="font-weight:500">${durCorta(r.duracionEstimada)}</div></div>
  <div><b>${esc(r.nombrePaciente)}</b><div class="mut">${datosPaciente(r)}</div></div>
  <div><div style="font-weight:600">${esc(r.procedimiento)}</div>${notasClinicas(r)}${barra(r) && `<div style="margin-top:8px">${barra(r)}</div>`}</div>
  <div>${esc(r.cirujano)}${capturista(r)}</div><div class="t-q">${esc(r.quirofano)}</div>${seg(r)}${pill(r)}</article>`;

const enCurso = r => `<article class="card cC c-prog">
  <div class="head"><span class="t-q big">${esc(r.quirofano)}</span>${seg(r)}</div>
  <div><div class="lbl">Procedimiento</div><div class="big">${esc(r.procedimiento)}</div></div>
  <div class="two"><div><div class="lbl">Paciente</div><b>${esc(r.nombrePaciente)}</b><div class="mut">${datosPaciente(r)}</div></div>
  <div><div class="lbl">Cirujano</div><b>${esc(r.cirujano)}</b>${capturista(r)}</div></div>${notasClinicas(r)}
  <div>${barra(r)}<div class="pm"><span>Inicio ${hm(inicio(r))}</span><span>Salida estimada ${hm(fin(r))}</span></div></div></article>`;

const siguiente = r => `<div class="nx ${r.estatus === FINALIZADA ? "nx-fin" : ""}"><span class="h">${hm(inicio(r))}</span>
  <div><b>${esc(r.procedimiento)}</b><div class="mut">${esc(r.quirofano)}, ${esc(r.cirujano)}</div>
  <div class="mut">${esc(r.nombrePaciente)} (${datosPaciente(r)})</div>${notasClinicas(r)}${capturista(r)}</div>${seg(r)}</div>`;

/** Ajuste de cuánto se ven las finalizadas: admin y capturista (el Visualizador solo mira). */
const botonPermanencia = () => estado.usuario?.rol === "VISUALIZADOR" ? "" : `<button class="btn sm ajuste-fin" data-a="permanencia"
  title="Tiempo que se ven las cirugías finalizadas">${IC.ajustes}Finalizadas: ${estado.permanencia ? `${estado.permanencia} min` : "ocultas"}</button>`;

export const dashboard = {
  barra: () => `<div class="toolbar">${leyenda()}${botonPermanencia()}${pager(nombreDia(diaDash()))}</div>`,
  modos: {
    1() {
      const { lista, extra } = pendientes();
      if (!lista.length) return SIN_CIRUGIAS;
      const filas = Math.ceil(lista.length / 3);
      return `<div class="gA${filas === 1 ? " fila1" : ""}" style="--rows:${filas}">${lista.map(tarjeta).join("")}</div>${masIndicador(extra)}`;
    },
    2() {
      const { lista, extra } = pendientes();
      if (!lista.length) return SIN_CIRUGIAS;
      return `<div class="rowsB"><div class="hB"><span>Hora</span><span>Paciente</span><span>Procedimiento</span><span>Cirujano</span><span>Sala</span><span>Aseguradora</span><span>Estatus</span></div>
        ${lista.map(fila).join("")}</div>${masIndicador(extra)}`;
    },
    3() {
      const { lista, activas, finalizadas, extra, total, enProgreso } = pendientes();
      if (!lista.length) return SIN_CIRUGIAS;
      const ahora = activas.filter(r => r.estatus === "EN PROGRESO");
      const despues = activas.filter(r => r.estatus !== "EN PROGRESO");
      return `<div class="kpis k3">${kpi(total, "cirugías pendientes")}${kpi(enProgreso, "en progreso")}${kpi(total - enProgreso, "en espera")}</div>
        <div class="splitC"><section><h2 class="colh"><span class="pill s-prog">En quirófano ahora</span></h2>
          <div class="stk">${ahora.length ? ahora.map(enCurso).join("") : vacio("Ninguna cirugía en curso.")}</div></section>
        <section><h2 class="colh"><span class="pill s-esp">Siguientes</span></h2>
          <div class="card" style="padding:6px 8px">${despues.map(siguiente).join("") || vacio("Sin cirugías siguientes.")}</div>${masIndicador(extra)}
          ${finalizadas.length ? `<h2 class="colh fin-h"><span class="pill s-fin">Finalizadas recientemente</span></h2>
          <div class="card" style="padding:6px 8px">${finalizadas.map(siguiente).join("")}</div>` : ""}</section></div>`;
    },
  },
};
