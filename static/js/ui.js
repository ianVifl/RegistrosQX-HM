import { $, esc, MOTIVO_MIN, MOTIVO_MAX, etiquetaDuracion } from "./utils.js";

/* ---------- Avisos (toasts) ---------- */
const MAX_AVISOS = 4;
const DURACION_MS = { ok: 3500, error: 7000 }; // los errores se quedan más tiempo
const TITULOS = { ok: "¡Listo!", error: "No se pudo completar" };
const ICONOS = {
  ok: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle class="c" cx="12" cy="12" r="10"/><path class="m" d="m7.5 12.5 3 3 6-6.5"/></svg>',
  error: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle class="c" cx="12" cy="12" r="10"/><path class="m" d="M12 7.5v5.5M12 16.5v.01"/></svg>',
};
const CERRAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>';

/** Muestra un aviso arriba al centro. `error = true` lo pinta en rojo y lo deja más tiempo. */
export function toast(mensaje, error = false) {
  const tipo = error ? "error" : "ok";
  const contenedor = $("toasts");
  while (contenedor.children.length >= MAX_AVISOS) contenedor.firstElementChild.remove();

  const el = document.createElement("div");
  el.className = `toast ${tipo}`;
  el.setAttribute("role", error ? "alert" : "status");
  el.innerHTML = `<span class="t-ic">${ICONOS[tipo]}</span>
    <div class="t-tx"><b>${TITULOS[tipo]}</b><span>${esc(mensaje)}</span></div>
    <button class="t-x" aria-label="Cerrar aviso">${CERRAR}</button>
    <i class="t-bar" style="animation-duration:${DURACION_MS[tipo]}ms"></i>`;

  const cerrar = () => {
    if (el.classList.contains("saliendo")) return;
    el.classList.add("saliendo");
    el.addEventListener("animationend", e => { if (e.target === el) el.remove(); });
    setTimeout(() => el.remove(), 400); // respaldo si el usuario desactivó las animaciones
  };
  el.querySelector(".t-x").onclick = cerrar;
  // La barra de progreso es el temporizador: al terminar cierra el aviso, y se pausa con el cursor encima.
  el.querySelector(".t-bar").addEventListener("animationend", cerrar);
  contenedor.append(el);
}

/* ---------- Confirmación modal ---------- */
const ICONOS_DLG = {
  editar: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>',
  peligro: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/></svg>',
  cancelar: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="m4.9 4.9 14.2 14.2"/></svg>',
  reloj: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 7v5l3 2"/></svg>',
};

/** Cuadro de confirmación. Resuelve true si el usuario confirma. `mensaje` admite HTML ya escapado. */
export function confirmar({ titulo, mensaje, boton = "Confirmar", peligro = false }) {
  const d = $("confirmar");
  d.innerHTML = `<form method="dialog" class="dlg ${peligro ? "peligro" : ""}">
    <span class="dlg-ic">${ICONOS_DLG[peligro ? "peligro" : "editar"]}</span>
    <h2>${esc(titulo)}</h2><p>${mensaje}</p>
    <div class="acts"><button class="btn" value="no">Cancelar</button>
    <button class="btn ${peligro ? "fill-dng" : "pri"}" value="si" autofocus>${esc(boton)}</button></div></form>`;
  return new Promise(resolver => {
    d.onclose = () => resolver(d.returnValue === "si"); // Esc cierra con returnValue vacío
    d.showModal();
  });
}

/** Pide el motivo de una cancelación. Resuelve el texto (sin espacios en los extremos) o null si se cierra. */
export function pedirMotivo({ titulo, mensaje, boton = "Cancelar cirugía" }) {
  const d = $("confirmar");
  d.innerHTML = `<form method="dialog" class="dlg peligro">
    <span class="dlg-ic">${ICONOS_DLG.cancelar}</span>
    <h2>${esc(titulo)}</h2><p>${mensaje}</p>
    <label class="motivo-lbl" for="motivo">Motivo de la cancelación</label>
    <textarea id="motivo" rows="3" maxlength="${MOTIVO_MAX}" placeholder="Ej. El paciente presentó fiebre y se reprogramará" autofocus></textarea>
    <span class="motivo-cnt" id="motivoCnt" aria-live="polite"></span>
    <div class="acts"><button class="btn" value="no">Volver</button>
    <button class="btn fill-dng" value="si" id="motivoOk">${esc(boton)}</button></div></form>`;
  const texto = $("motivo"), ok = $("motivoOk"), cnt = $("motivoCnt");
  const revisar = () => {
    const n = texto.value.trim().length;
    ok.disabled = n < MOTIVO_MIN;
    cnt.textContent = n < MOTIVO_MIN ? `Mínimo ${MOTIVO_MIN} caracteres (${n}/${MOTIVO_MIN})` : `${n}/${MOTIVO_MAX}`;
  };
  texto.oninput = revisar;
  revisar();
  return new Promise(resolver => {
    d.onclose = () => resolver(d.returnValue === "si" ? texto.value.trim() : null);
    d.returnValue = "";
    d.showModal();
  });
}

/* ---------- Tiempo que se ven las finalizadas ---------- */
const OPCIONES_PERMANENCIA = [0, 15, 30, 45, 60, 90, 120, 180, 240];
const textoMinutos = m => m === 0 ? "No mostrarlas" : m % 30 === 0 ? etiquetaDuracion(m) : `${m} minutos`;

/** Resuelve los minutos elegidos o null si se cierra. */
export function elegirPermanencia(actual) {
  const d = $("confirmar");
  const opciones = [...new Set([...OPCIONES_PERMANENCIA, actual])].sort((a, b) => a - b);
  d.innerHTML = `<form method="dialog" class="dlg">
    <span class="dlg-ic">${ICONOS_DLG.reloj}</span>
    <h2>Cirugías finalizadas</h2>
    <p>Tiempo que una cirugía finalizada sigue en el Dashboard. Solo ocupa lugar si sobra espacio. Aplica a todas las pantallas.</p>
    <label class="motivo-lbl" for="perm">Mostrarlas durante</label>
    <select id="perm" class="dlg-select">${opciones.map(m => `<option value="${m}" ${m === actual ? "selected" : ""}>${textoMinutos(m)}</option>`).join("")}</select>
    <div class="acts"><button class="btn" value="no">Cancelar</button>
    <button class="btn pri" value="si">Guardar</button></div></form>`;
  return new Promise(resolver => {
    d.onclose = () => resolver(d.returnValue === "si" ? Number($("perm").value) : null);
    d.returnValue = "";
    d.showModal();
  });
}
