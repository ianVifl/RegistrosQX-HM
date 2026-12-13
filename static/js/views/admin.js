import { estado, lunes, mesReporte, esAdmin } from "../state.js";
import { IC } from "../icons.js";
import { esc, hm, inicio, agruparPorDia, nombreDia, rangoSemana, sumarDias, ESTATUS, MESES, PRIMER_ANIO, rangoMes, realizadas, infoEstatus } from "../utils.js";
import { pill, segNombre, asegurada, kpi, vacio, leyenda, pager, botonesDescarga, datosPaciente } from "../components.js";

const SIN_DATOS = vacio("No hay cirugías en esta semana.");
const semana = () => ({ desde: lunes(), hasta: sumarDias(lunes(), 6) });

/* ---------- Estadísticas de la semana (se calculan con la lista ya cargada) ----------
   Los indicadores cuentan solo las cirugías que sucedieron; las canceladas aparecen únicamente en "Por estatus". */
const conteo = (lista, campo) => lista.reduce((m, r) => ({ ...m, [r[campo]]: (m[r[campo]] || 0) + 1 }), {});
function kpis() {
  const lista = realizadas(estado.datos), n = lista.length || 1;
  const promedio = Math.round(lista.reduce((s, r) => s + r.duracionEstimada, 0) / n);
  return `<div class="kpis">${kpi(lista.length, "cirugías en la semana")}${kpi(`${promedio} min`, "duración promedio")}
  ${kpi(`${Math.round(lista.filter(asegurada).length / n * 100)}%`, "con aseguradora")}
  ${kpi(lista.filter(r => r.estatus === "FINALIZADA").length, "finalizadas")}</div>`;
}
const barras = (mapa, color, nombre = k => k) => {
  const total = Object.values(mapa).reduce((s, v) => s + v, 0) || 1;
  return `<div class="bars">${Object.entries(mapa).map(([k, v]) =>
    `<div><span>${esc(nombre(k))}</span><span class="bar"><i style="width:${v / total * 100}%;background:${color}"></i></span><b>${v}</b></div>`).join("")}</div>`;
};
const graficas = () => `<div class="card panel"><h2>Por estatus</h2>${barras(conteo(estado.datos, "estatus"), "var(--brand)", k => ESTATUS[k]?.txt ?? k)}</div>
  <div class="card panel"><h2>Por quirófano</h2>${barras(conteo(realizadas(estado.datos), "quirofano"), "var(--accent)")}</div>`;
/** Procedimiento y, si se canceló, su motivo debajo. */
const procedimiento = r => `${esc(r.procedimiento)}${r.motivoCancelacion ? `<br><span class="mut motivo-linea">Motivo: ${esc(r.motivoCancelacion)}</span>` : ""}`;

/* ---------- Listado agrupado por día ---------- */
const conteoTxt = n => `${n} cirugía${n > 1 ? "s" : ""}`;
const filaTabla = r => `<div class="lr adm"><span class="t">${hm(inicio(r))}</span>
  <span><b>${esc(r.nombrePaciente)}</b><br><span class="mut">${datosPaciente(r)}</span></span><span>${procedimiento(r)}</span>
  <span class="t-q">${esc(r.quirofano)}</span>${pill(r)}${segNombre(r)}
  <span style="display:flex;gap:6px">${botonesDescarga({ id: r.id }, "", r.nombrePaciente)}</span></div>`;

const tabla = () => !estado.datos.length ? SIN_DATOS : `<div class="lst">
  <div class="lh adm"><span>Hora</span><span>Paciente</span><span>Procedimiento</span><span>Sala</span><span>Estatus</span><span>Aseguradora</span><span>Descargar</span></div>
  ${agruparPorDia(estado.datos).map(([d, filas]) => `<div class="dia-h"><b>${nombreDia(d)}</b><span class="mut">${conteoTxt(filas.length)}</span>
    <span class="dia-dl">${botonesDescarga({ desde: d, hasta: d }, "", nombreDia(d))}</span></div>${filas.map(filaTabla).join("")}`).join("")}</div>`;

const tarjetas = () => !estado.datos.length ? SIN_DATOS : agruparPorDia(estado.datos).map(([d, filas]) => `<section class="dia-grupo">
  <div class="head-row"><h3>${nombreDia(d)} <span class="mut">(${conteoTxt(filas.length)})</span></h3><span class="dia-dl">${botonesDescarga({ desde: d, hasta: d }, "", nombreDia(d))}</span></div>
  <div class="cards3">${filas.map(r => `<article class="card cm c-${infoEstatus(r).cls}">
    <div class="r"><b>${hm(inicio(r))} ${esc(r.quirofano)}</b>${pill(r)}</div>
    <div><b>${procedimiento(r)}</b><div class="mut">${esc(r.nombrePaciente)} (${datosPaciente(r)})</div></div>
    <div class="r">${segNombre(r)}<span style="display:flex;gap:6px">${botonesDescarga({ id: r.id }, "", r.nombrePaciente)}</span></div></article>`).join("")}</div></section>`).join("");

const botonHistorico = () => esAdmin()
  ? `<button class="btn sm" data-a="historico" title="Todas las cirugías registradas, sin límite de fechas">${IC.dl}Histórico completo (XLSX)</button>`
  : "";

/** Reporte de un mes cualquiera: mes y año en selects; al cambiarlos, los botones apuntan al nuevo rango. */
function reporteMes() {
  const [anio, mes] = mesReporte().split("-").map(Number);
  const anios = Array.from({ length: new Date().getFullYear() + 2 - PRIMER_ANIO }, (_, i) => PRIMER_ANIO + i);
  const opcion = (valor, texto, actual) => `<option value="${valor}" ${valor === actual ? "selected" : ""}>${texto}</option>`;
  return `<div class="reporte-mes" role="group" aria-label="Reporte mensual">
    <select id="rmes" data-c="mes" aria-label="Mes del reporte">${MESES.map((m, i) => opcion(i + 1, m, mes)).join("")}</select>
    <select id="ranio" data-c="mes" aria-label="Año del reporte">${anios.map(a => opcion(a, a, anio)).join("")}</select>
    ${botonesDescarga(rangoMes(mesReporte()), "Mes ", `${MESES[mes - 1]} ${anio}`)}</div>`;
}

const encabezado = () => `<div class="head-row">${pager(`Semana del ${rangoSemana(lunes())}`)}
  <div class="acciones-semana">${botonesDescarga(semana(), "Semana ")}${reporteMes()}${botonHistorico()}</div></div>`;

/* ---------- Búsqueda en todo el historial (paginada en el servidor) ---------- */
const buscador = () => {
  const q = estado.busqueda?.q ?? "";
  return `<form class="busca" data-f="buscar" role="search">
    <input id="bq" type="search" value="${esc(q)}" placeholder="Buscar por paciente o cirujano en todo el historial" aria-label="Buscar por paciente o cirujano" autocomplete="off">
    <button class="btn pri">${IC.lupa}Buscar</button>
    ${q ? `<button type="button" class="btn" data-a="bclear">Volver a la semana</button>` : ""}</form>`;
};

const fecha = r => inicio(r).toLocaleDateString("es-MX", { day: "2-digit", month: "short", year: "numeric" });
const filaResultado = r => `<div class="lr bus"><span><b>${fecha(r)}</b><br><span class="mut">${hm(inicio(r))}</span></span>
  <span><b>${esc(r.nombrePaciente)}</b><br><span class="mut">${datosPaciente(r)}</span></span><span>${procedimiento(r)}</span>
  <span>${esc(r.cirujano)}</span><span class="t-q">${esc(r.quirofano)}</span>${pill(r)}
  <span style="display:flex;gap:6px">${botonesDescarga({ id: r.id }, "", r.nombrePaciente)}</span></div>`;

function resultados() {
  const { q, resultado: r } = estado.busqueda;
  if (!r) return vacio("Buscando…");
  const titulo = `${r.total} resultado${r.total === 1 ? "" : "s"} para “${esc(q)}”`;
  if (!r.total) return `<div class="head-row"><h2>${titulo}</h2></div>${vacio("Ninguna cirugía coincide con la búsqueda.")}`;
  const paginador = `<div class="pager" role="group" aria-label="Páginas de resultados">
    <button class="btn sm ic" data-a="bpag" data-d="-1" aria-label="Página anterior" ${r.pagina <= 1 ? "disabled" : ""}>${IC.izq}</button>
    <span class="pager-t" aria-live="polite">Página ${r.pagina} de ${r.paginas}</span>
    <button class="btn sm ic" data-a="bpag" data-d="1" aria-label="Página siguiente" ${r.pagina >= r.paginas ? "disabled" : ""}>${IC.der}</button></div>`;
  return `<div class="head-row"><h2>${titulo}</h2>${paginador}</div>
    <div class="lst"><div class="lh bus"><span>Fecha</span><span>Paciente</span><span>Procedimiento</span><span>Cirujano</span><span>Sala</span><span>Estatus</span><span>Descargar</span></div>
    ${r.items.map(filaResultado).join("")}</div>`;
}

/** Con una búsqueda activa, cualquier modo muestra los resultados en lugar de la semana. */
const oBusqueda = vista => () => estado.busqueda ? resultados() : vista();

export const admin = {
  barra: () => `${buscador()}${leyenda({ administracion: true })}`,
  modos: {
    1: oBusqueda(() => `${encabezado()}${kpis()}${tabla()}`),
    2: oBusqueda(() => `<div class="side"><aside class="stk"><div class="card panel">${pager(`Semana del ${rangoSemana(lunes())}`)}
      <div class="acts" style="flex-direction:column">${botonesDescarga(semana(), "Semana ")}${reporteMes()}${botonHistorico()}</div></div>${graficas()}</aside><section>${kpis()}${tabla()}</section></div>`),
    3: oBusqueda(() => `${encabezado()}${kpis()}<div class="two" style="margin-bottom:8px">${graficas()}</div>${tarjetas()}`),
  },
};
