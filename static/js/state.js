import { hoy, lunesDe } from "./utils.js";

const CLAVE = "hm.preferencias";

/** Estado compartido de la app. `null` en diaDash/semana significa "el actual". */
export const estado = {
  pagina: "dash",
  tema: "blanco",
  modos: { reg: 1, dash: 1, adm: 1, est: 1 },
  datos: [],
  abierto: null,   // id del registro expandido para editar
  panel: false,    // panel lateral de alta (Registro, Mode 3)
  diaDash: null,   // día mostrado en Dashboard
  semana: null,    // lunes de la semana mostrada en Registro y Administración
  usuario: null,   // { nombre, rol, ... } de /auth/yo
  busqueda: null,  // { q, pagina, resultado } en Administración; null = vista normal de la semana
  mesReporte: null, // "YYYY-MM" del reporte mensual en Administración; null = el mes actual
  aseguradoras: [], // nombres ya usados, sugeridos en el formulario
  medicos: [],      // catálogo completo; el formulario ofrece solo los activos
  equipos: [],      // catálogo completo; ídem
  permanencia: 60,  // minutos que una finalizada sigue en el Dashboard (configuración compartida)
  anioStats: null,  // año mostrado en Estadísticas; null = el actual
  stats: null,      // respuesta de /estadisticas
};

export const diaDash = () => estado.diaDash ?? hoy();
export const lunes = () => estado.semana ?? lunesDe(hoy());
export const mesReporte = () => estado.mesReporte ?? hoy().slice(0, 7);
export const anioStats = () => estado.anioStats ?? Number(hoy().slice(0, 4));

/** Páginas por rol. El backend aplica los mismos permisos: esto solo evita mostrar lo que daría 403. */
const PAGINAS = { ADMIN: ["reg", "dash", "adm", "est"], CAPTURISTA: ["reg", "dash", "adm", "est"], VISUALIZADOR: ["dash"] };
export const paginasPermitidas = () => PAGINAS[estado.usuario?.rol] ?? [];
export const esAdmin = () => estado.usuario?.rol === "ADMIN";

export function restaurar() {
  try {
    const g = JSON.parse(localStorage.getItem(CLAVE) || "{}");
    if (g.tema) estado.tema = g.tema;
    if (g.modos) Object.assign(estado.modos, g.modos);
  } catch { /* localStorage no disponible: se usan los valores por defecto */ }
}

export function persistir() {
  try { localStorage.setItem(CLAVE, JSON.stringify({ tema: estado.tema, modos: estado.modos })); } catch { /* ignorar */ }
}
