"""Conteos para la página Estadísticas y la hoja "Resumen" de los reportes XLSX.

Se calculan en Python sobre la lista de cirugías en lugar de con GROUP BY en SQL: con el volumen del
hospital (unos miles de cirugías al año) es rápido y así hay una sola implementación para ambos usos.
Cuentan todas las cirugías, canceladas incluidas; el desglose por estatus muestra cuántas se cancelaron.
"""
from collections import Counter

from app.schemas import es_particular

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
         "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
ESTATUS = {"PROGRAMADA": "En espera", "EN PROGRESO": "En progreso", "FINALIZADA": "Finalizada", "CANCELADA": "Cancelada"}
SEXO = {"FEMENINO": "Femenino", "MASCULINO": "Masculino"}
TOP_CIRUJANOS = 5
SIN_ESPECIALIDAD = "Sin especificar"  # cirugías anteriores al catálogo de médicos


def grupo_edad(edad: int) -> str:
    """Grupos de edad habituales en salud en México: adulto mayor desde los 60 años."""
    if edad < 18:
        return "Pediátrico (0 a 17)"
    if edad < 60:
        return "Adulto (18 a 59)"
    return "Adulto mayor (60 o más)"


def _conteo(contador: Counter) -> list[dict]:
    """De mayor a menor; en empate, por nombre."""
    return [{"nombre": k, "total": v} for k, v in sorted(contador.items(), key=lambda kv: (-kv[1], kv[0].lower()))]


def _lideres(contador: Counter) -> dict | None:
    if not contador:
        return None
    maximo = max(contador.values())
    return {"nombres": sorted((k for k, v in contador.items() if v == maximo), key=str.lower), "total": maximo}


def calcular(cirugias) -> dict:
    aseguradoras = Counter(c.aseguradora.strip() for c in cirugias if not es_particular(c.aseguradora))
    particulares = sum(1 for c in cirugias if es_particular(c.aseguradora))
    por_cirujano = _conteo(Counter(c.cirujano for c in cirugias))
    meses = Counter((c.fechaCirugia.year, c.fechaCirugia.month) for c in cirugias)
    dias = Counter(c.fechaCirugia.weekday() for c in cirugias)
    return {
        "total": len(cirugias),
        "particulares": particulares,
        "conAseguradora": len(cirugias) - particulares,
        "aseguradoraTop": _lideres(aseguradoras),
        "porEstatus": _conteo(Counter(ESTATUS.get(c.estatus, c.estatus) for c in cirugias)),
        "porAseguradora": _conteo(aseguradoras),
        "porCirujano": por_cirujano,
        "topCirujanos": por_cirujano[:TOP_CIRUJANOS],
        "porEspecialidad": _conteo(Counter(c.especialidad or SIN_ESPECIALIDAD for c in cirugias)),
        # Una cirugía con 3 equipos suma 1 a cada uno: cuenta en cuántas cirugías se usó cada equipo
        "porEquipo": _conteo(Counter(e.nombre for c in cirugias for e in c.equipos)),
        "porQuirofano": _conteo(Counter(c.quirofano for c in cirugias)),
        "porSexo": _conteo(Counter(SEXO.get(c.sexo, c.sexo) for c in cirugias)),
        "porGrupoEdad": _conteo(Counter(grupo_edad(c.edad) for c in cirugias)),
        "porDiaSemana": [{"nombre": d, "total": dias[i]} for i, d in enumerate(DIAS)],
        "porMes": [{"anio": a, "mes": m, "nombre": f"{MESES[m - 1]} {a}", "total": n} for (a, m), n in sorted(meses.items())],
        "porCapturista": _conteo(Counter(c.capturista or "(sin registro)" for c in cirugias)),
    }


def del_anio(cirugias, anio: int) -> dict:
    """Para la página Estadísticas: los 12 meses del año, también los que no tienen cirugías."""
    datos = calcular(cirugias)
    por_mes = {m["mes"]: m["total"] for m in datos["porMes"]}
    datos["porMes"] = [{"mes": m, "nombre": MESES[m - 1], "total": por_mes.get(m, 0)} for m in range(1, 13)]
    return {"anio": anio, **datos}
