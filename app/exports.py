import io
from datetime import date, datetime, timedelta
from xml.sax.saxutils import escape

from fastapi import Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app import bitacora, estadisticas
from app.schemas import CANCELADA, PARTICULAR, es_particular, normalizar_aseguradora

MEDIA = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}

FECHA, HORA, FECHA_HORA = "dd/mm/yyyy", "hh:mm", "dd/mm/yyyy hh:mm"  # formatos de celda de Excel


def _fin(c) -> datetime:
    return c.fechaCirugia + timedelta(minutes=c.duracionEstimada)


def _tipo_pago(c) -> str:
    return PARTICULAR if es_particular(c.aseguradora) else "Aseguradora"


# XLSX: todos los datos útiles para filtrar y hacer tablas dinámicas. Fechas y horas como valores de
# Excel (no texto) para que se puedan ordenar y agrupar. (nombre, valor, formato de celda)
COLUMNAS_XLSX = [
    ("ID", lambda c: c.id, None),
    ("Fecha", lambda c: c.fechaCirugia.date(), FECHA),
    ("Día", lambda c: estadisticas.DIAS[c.fechaCirugia.weekday()], None),
    ("Mes", lambda c: estadisticas.MESES[c.fechaCirugia.month - 1], None),
    ("Año", lambda c: c.fechaCirugia.year, None),
    ("Hora de inicio", lambda c: c.fechaCirugia.time(), HORA),
    ("Fin estimado", _fin, FECHA_HORA),
    ("Duración (min)", lambda c: c.duracionEstimada, None),
    ("Quirófano", lambda c: c.quirofano, None),
    ("Paciente", lambda c: c.nombrePaciente, None),
    ("Edad", lambda c: c.edad, None),
    ("Grupo de edad", lambda c: estadisticas.grupo_edad(c.edad), None),
    ("Sexo", lambda c: estadisticas.SEXO.get(c.sexo, c.sexo), None),
    ("Procedimiento", lambda c: c.procedimiento, None),
    ("Diagnóstico", lambda c: c.diagnostico, None),
    ("Servicios especiales", lambda c: c.serviciosEspeciales, None),
    ("Cirujano", lambda c: c.cirujano, None),
    ("Especialidad", lambda c: c.especialidad or estadisticas.SIN_ESPECIALIDAD, None),
    ("Equipos", lambda c: c.nombresEquipos, None),
    ("Tipo de pago", _tipo_pago, None),
    ("Aseguradora", lambda c: normalizar_aseguradora(c.aseguradora), None),
    ("Estatus", lambda c: c.estatus, None),
    ("Motivo de cancelación", lambda c: c.motivoCancelacion, None),
    ("Finalizada el", lambda c: c.finalizadaEn, FECHA_HORA),
    ("Nota postquirúrgica", lambda c: c.notaPostquirurgica, None),
    ("Capturista", lambda c: c.capturista, None),
    ("Capturada el", lambda c: c.fechaDeRegistro, FECHA_HORA),
    ("Días de anticipación", lambda c: (c.fechaCirugia.date() - c.fechaDeRegistro.date()).days, None),
    ("Última persona que la modificó", lambda c: c.actualizadoPor.nombre if c.actualizadoPor else None, None),
    ("Última actualización", lambda c: c.actualizadoEn, FECHA_HORA),
]

# PDF horizontal: las columnas deben sumar ≤ 782 pt. "\n" = salto de línea dentro de la celda.
COLUMNAS_PDF = [
    ("Fecha", lambda c: f"{c.fechaCirugia:%d/%m/%Y}\n{c.fechaCirugia:%H:%M}"),
    ("Quirófano", lambda c: c.quirofano),
    ("Paciente", lambda c: f"{c.nombrePaciente}\n{c.edad} años · {estadisticas.SEXO.get(c.sexo, c.sexo)}"),
    ("Procedimiento", lambda c: c.procedimiento),
    ("Diagnóstico", lambda c: c.diagnostico or ""),
    ("Servicios especiales", lambda c: c.serviciosEspeciales or ""),
    ("Cirujano", lambda c: f"{c.cirujano}\n{c.especialidad}" if c.especialidad else c.cirujano),
    ("Duración (min)", lambda c: c.duracionEstimada),
    ("Estatus", lambda c: c.estatus),
    ("Aseguradora", lambda c: normalizar_aseguradora(c.aseguradora)),
    ("Capturista", lambda c: c.capturista or ""),
    ("Capturada", lambda c: f"{c.fechaDeRegistro:%d/%m/%Y}\n{c.fechaDeRegistro:%H:%M}"),
]
# Mínimos medidos con reportlab.pdfbase.pdfmetrics.stringWidth (texto + 6 pt de padding), para que ninguna palabra
# se parta: "Quirófano 1" 48, "Apendicectomía" 64, "transoperatorio" 60, "Duración" 41, "PROGRAMADA" 64, "Aseguradora" 56,
# "Otorrinolaringología" 77 (la especialidad va bajo el nombre del cirujano).
ANCHOS_PDF = [50, 50, 94, 80, 80, 70, 80, 42, 64, 58, 62, 52]

# Con alguna cancelada se agrega el motivo y las demás columnas se angostan.
COLUMNAS_PDF_CON_MOTIVO = COLUMNAS_PDF + [("Motivo de cancelación", lambda c: c.motivoCancelacion or "")]
ANCHOS_PDF_CON_MOTIVO = [48, 48, 76, 66, 62, 60, 78, 42, 64, 56, 56, 48, 78]


def detalle_pdf(c) -> str:
    """Equipos y nota postquirúrgica: texto que puede ser largo, en un renglón a todo lo ancho bajo la cirugía."""
    partes = [f"{etiqueta}: {texto}" for etiqueta, texto in
              (("Equipos", c.nombresEquipos), ("Nota postquirúrgica", c.notaPostquirurgica)) if texto]
    return "\n".join(partes)


def columnas_pdf(cirugias) -> tuple[list, list]:
    """La columna "Motivo de cancelación" solo aparece en el PDF si hay alguna cirugía cancelada."""
    if any(c.estatus == CANCELADA for c in cirugias):
        return COLUMNAS_PDF_CON_MOTIVO, ANCHOS_PDF_CON_MOTIVO
    return COLUMNAS_PDF, ANCHOS_PDF


COLUMNAS_BITACORA = [
    ("Fecha", lambda b: b.fecha.strftime("%d/%m/%Y")),
    ("Hora", lambda b: b.fecha.strftime("%H:%M:%S")),
    ("Usuario", bitacora.autor),
    ("Acción", lambda b: b.accion),
    ("Entidad", lambda b: b.entidad),
    ("ID", lambda b: b.entidadId or ""),
    ("Detalle", bitacora.resumen),
]
ANCHOS_BITACORA = [52, 46, 140, 85, 55, 30, 370]


def _es_mes_completo(desde: date, hasta: date) -> bool:
    """Del día 1 al último día del mismo mes."""
    return desde.day == 1 and (hasta.year, hasta.month) == (desde.year, desde.month) \
        and (hasta + timedelta(days=1)).day == 1


def titulo_rango(desde: date, hasta: date) -> str:
    if desde == hasta:
        return f"Cirugías del {desde:%d/%m/%Y}"
    if _es_mes_completo(desde, hasta):
        return f"Cirugías de {estadisticas.MESES[desde.month - 1].lower()} de {desde.year}"
    return f"Cirugías del {desde:%d/%m/%Y} al {hasta:%d/%m/%Y}"


def nombre_rango(desde: date, hasta: date) -> str:
    """Nombre del archivo sin extensión: cirugias_2026-10-20, cirugias_2026-10 o cirugias_2026-10-20_a_2026-10-26."""
    if desde == hasta:
        return f"cirugias_{desde.isoformat()}"
    if _es_mes_completo(desde, hasta):
        return f"cirugias_{desde:%Y-%m}"
    return f"cirugias_{desde.isoformat()}_a_{hasta.isoformat()}"


_AZUL = "1D4ED8"


def _cabecera(celdas) -> None:
    for celda in celdas:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=_AZUL)
        celda.alignment = Alignment(vertical="center")


def _ajustar_anchos(ws, maximo: int = 45) -> None:
    for i, col in enumerate(ws.columns, start=1):
        ancho = max(len(str(celda.value)) if celda.value is not None else 0 for celda in col)
        ws.column_dimensions[get_column_letter(i)].width = min(max(ancho, 6) + 3, maximo)


def generar_xlsx(filas, titulo: str, columnas, hoja: str = "Cirugías", resumen: dict | None = None) -> bytes:
    """`columnas`: (nombre, valor) o (nombre, valor, formato de celda). `resumen`: agrega la hoja "Resumen"."""
    wb = Workbook()
    ws = wb.active
    ws.title = hoja  # Excel no admite / : ? * [ ] en el nombre de la hoja, por eso no se usa el título
    ws.append([nombre for nombre, *_ in columnas])
    _cabecera(ws[1])
    for fila in filas:
        ws.append([f(fila) for _, f, *_ in columnas])
    for i, (_, _, *formato) in enumerate(columnas, start=1):
        for (celda,) in ws.iter_rows(min_row=2, min_col=i, max_col=i):
            celda.alignment = Alignment(vertical="top", wrap_text=True)  # diagnóstico y servicios pueden ser largos
            if formato and formato[0]:
                celda.number_format = formato[0]
    _ajustar_anchos(ws)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions  # flechas de filtro en los encabezados
    if resumen is not None:
        _hoja_resumen(wb, titulo, resumen)
    wb.properties.title = titulo
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


SECCIONES_RESUMEN = [
    ("Por estatus", "porEstatus"), ("Por quirófano", "porQuirofano"), ("Por cirujano", "porCirujano"),
    ("Por especialidad", "porEspecialidad"), ("Por equipo", "porEquipo"), ("Por aseguradora", "porAseguradora"), ("Por sexo", "porSexo"), ("Por grupo de edad", "porGrupoEdad"),
    ("Por día de la semana", "porDiaSemana"), ("Por mes", "porMes"), ("Por capturista", "porCapturista"),
]


def _hoja_resumen(wb, titulo: str, r: dict) -> None:
    """Totales y conteos del mismo conjunto de cirugías del reporte. Cada conteo con su porcentaje."""
    ws = wb.create_sheet("Resumen")
    ws.append([f"Resumen: {titulo}"])
    ws["A1"].font = Font(bold=True, size=14)
    total = r["total"]
    pct = lambda n: n / total if total else 0
    lider = r["aseguradoraTop"]
    ws.append([])
    for etiqueta, valor, porcentaje in [
        ("Total de cirugías", total, None),
        ("Particulares", r["particulares"], pct(r["particulares"])),
        ("Con aseguradora", r["conAseguradora"], pct(r["conAseguradora"])),
        ("Aseguradora con más cirugías", f"{', '.join(lider['nombres'])} ({lider['total']})" if lider else "-", None),
    ]:
        ws.append([etiqueta, valor, porcentaje])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
        ws.cell(ws.max_row, 3).number_format = "0.0%"
    for nombre, clave in SECCIONES_RESUMEN:
        ws.append([])
        ws.append([nombre, "Cirugías", "%"])
        _cabecera(ws[ws.max_row])
        for fila in r[clave]:
            ws.append([fila["nombre"], fila["total"], pct(fila["total"])])
            ws.cell(ws.max_row, 3).number_format = "0.0%"
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 10


def generar_pdf(filas, titulo: str, columnas, anchos, detalle=None) -> bytes:
    """`detalle(fila)`: texto opcional que se agrega en un renglón a todo lo ancho debajo de la fila."""
    estilos = getSampleStyleSheet()
    celda = ParagraphStyle("celda", parent=estilos["BodyText"], fontSize=8, leading=10)
    cabecera = ParagraphStyle("cab", parent=celda, textColor=colors.white, fontName="Helvetica-Bold")

    def p(valor, estilo):
        # escape: reportlab interpreta marcado; "\n" se convierte en salto de línea dentro de la celda
        return Paragraph(escape(str(valor)).replace("\n", "<br/>"), estilo)

    datos = [[p(n, cabecera) for n, _ in columnas]]
    estilo_detalle = []
    fondo = colors.HexColor("#F4F6FA")
    for i, fila in enumerate(filas):
        datos.append([p(f(fila), celda) for _, f in columnas])
        texto = detalle(fila) if detalle else ""
        if texto:
            datos.append([p(texto, celda)] + [""] * (len(columnas) - 1))
            r = len(datos) - 1
            estilo_detalle.append(("SPAN", (0, r), (-1, r)))
            # El renglón de detalle lleva el mismo fondo que su cirugía para que se lean como una sola
            estilo_detalle.append(("BACKGROUND", (0, r - 1), (-1, r), fondo if i % 2 else colors.white))
    tabla = Table(datos, repeatRows=1, colWidths=anchos)
    tabla.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 3),  # muchas columnas: el padding por defecto (6) parte las palabras
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1D4ED8")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, fondo]),
        *estilo_detalle,
    ]))
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), title=titulo,
                            leftMargin=30, rightMargin=30, topMargin=30, bottomMargin=30)
    doc.build([Paragraph(escape(titulo), estilos["Title"]), Spacer(1, 10), tabla])
    return buf.getvalue()


def respuesta_archivo(filas, formato: str, titulo: str, nombre: str,
                      columnas=None, anchos=None, hoja: str = "Cirugías") -> Response:
    """Sin `columnas`, las filas son cirugías: PDF compacto, o XLSX con todas las columnas y hoja Resumen."""
    if columnas is not None:
        contenido = (generar_pdf(filas, titulo, columnas, anchos) if formato == "pdf"
                     else generar_xlsx(filas, titulo, columnas, hoja))
    elif formato == "pdf":
        contenido = generar_pdf(filas, titulo, *columnas_pdf(filas), detalle=detalle_pdf)
    else:
        contenido = generar_xlsx(filas, titulo, COLUMNAS_XLSX, hoja, resumen=estadisticas.calcular(filas))
    return Response(
        content=contenido,
        media_type=MEDIA[formato],
        headers={"Content-Disposition": f'attachment; filename="{nombre}.{formato}"'},
    )
