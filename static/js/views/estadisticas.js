import { estado, anioStats } from "../state.js";
import { esc, PRIMER_ANIO } from "../utils.js";
import { kpi, vacio } from "../components.js";

const COLOR_ESTATUS = { "En espera": "var(--blue)", "En progreso": "var(--green)", Finalizada: "var(--gray)", Cancelada: "var(--red)" };
const porcentaje = (n, total) => (total ? Math.round(n / total * 100) : 0);

/** Barras horizontales escaladas al valor más alto. `color` puede ser fijo o depender del nombre. */
function barras(filas, color, sinDatos) {
  if (!filas.length) return `<p class="mut">${sinDatos}</p>`;
  const max = Math.max(...filas.map(f => f.total));
  const tono = typeof color === "function" ? color : () => color;
  return `<div class="bars est">${filas.map(f => `<div><span title="${esc(f.nombre)}">${esc(f.nombre)}</span>
    <span class="bar"><i style="width:${f.total / max * 100}%;background:${tono(f.nombre)}"></i></span><b>${f.total}</b></div>`).join("")}</div>`;
}

/** Columnas verticales, una por mes. La altura máxima es 80% para dejar lugar al número y al mes. */
function meses(porMes) {
  const max = Math.max(1, ...porMes.map(m => m.total));
  const resumen = porMes.map(m => `${m.nombre}: ${m.total}`).join(", ");
  return `<div class="meses" role="img" aria-label="Cirugías por mes. ${resumen}">${porMes.map(m => `<div class="mes" title="${m.nombre}: ${m.total}">
    <b>${m.total || ""}</b><i style="height:${m.total / max * 80}%"></i><span>${m.nombre.slice(0, 3)}</span></div>`).join("")}</div>`;
}

function contenido() {
  const s = estado.stats;
  if (!s) return vacio("Cargando…");
  if (!s.total) return vacio(`No hay cirugías registradas en ${s.anio}.`);
  const top = s.aseguradoraTop;
  return `<div class="kpis">
    ${kpi(s.total, "cirugías en total")}
    ${kpi(s.particulares, `particulares (${porcentaje(s.particulares, s.total)}%)`)}
    ${kpi(s.conAseguradora, `con aseguradora (${porcentaje(s.conAseguradora, s.total)}%)`)}
    <div class="card kpi kpi-texto"><span>Aseguradora con más cirugías</span><b>${top ? esc(top.nombres.join(", ")) : "—"}</b>
      ${top ? `<span>${top.total} cirugía${top.total === 1 ? "" : "s"}</span>` : ""}</div></div>
  <div class="card panel"><h2>Cirugías por mes</h2>${meses(s.porMes)}</div>
  <div class="est-grid">
    <div class="card panel"><h2>Top ${s.topCirujanos.length} de cirujanos</h2>${barras(s.topCirujanos, "var(--accent)", "Sin cirujanos.")}</div>
    <div class="card panel"><h2>Cirugías por aseguradora</h2>${barras(s.porAseguradora, "var(--violet)", "Ninguna cirugía con aseguradora.")}</div>
    <div class="card panel"><h2>Por especialidad</h2>${barras(s.porEspecialidad, "var(--brand)", "Sin datos.")}</div>
    <div class="card panel"><h2>Uso de equipos</h2>${barras(s.porEquipo, "var(--green)", "Ninguna cirugía con equipos registrados.")}</div>
    <div class="card panel"><h2>Por estatus</h2>${barras(s.porEstatus, n => COLOR_ESTATUS[n] ?? "var(--brand)", "Sin datos.")}</div>
  </div>`;
}

function selectorAnio() {
  const actual = anioStats();
  const anios = Array.from({ length: new Date().getFullYear() + 2 - PRIMER_ANIO }, (_, i) => PRIMER_ANIO + i);
  return `<label class="anio">Año <select id="sanio" data-c="anioStats">${anios.map(a =>
    `<option value="${a}" ${a === actual ? "selected" : ""}>${a}</option>`).join("")}</select></label>`;
}

/** Misma vista en los tres modos: el botón de vista se oculta en esta página. */
const vista = () => contenido();

export const estadisticas = {
  barra: () => `<div class="head-row"><h2>Estadísticas de ${anioStats()}</h2>${selectorAnio()}</div>`,
  modos: { 1: vista, 2: vista, 3: vista },
};
