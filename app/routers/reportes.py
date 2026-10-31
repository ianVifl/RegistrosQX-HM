from datetime import date

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app import config, crud, exports, seguridad
from app.database import get_db
from app.validaciones import validar_rango

router = APIRouter(prefix="/reportes", tags=["reportes"], dependencies=[Depends(seguridad.editor)])


@router.get("/exportar")
def exportar_rango(
    desde: date,
    hasta: date,
    formato: str = Depends(seguridad.formato_permitido),
    db: Session = Depends(get_db),
) -> Response:
    """Un día (desde == hasta), una semana, un mes o cualquier rango de hasta 31 días."""
    validar_rango(desde, hasta)
    cirugias = crud.obtenerCirugiasPorRango(db, desde, hasta)
    return exports.respuesta_archivo(cirugias, formato, exports.titulo_rango(desde, hasta), exports.nombre_rango(desde, hasta))


@router.get("/historico", dependencies=[Depends(seguridad.solo_admin)])
def exportar_historico(db: Session = Depends(get_db)) -> Response:
    """Todas las cirugías registradas, de la más antigua a la más reciente, en XLSX (sin límite de fechas)."""
    hoy = config.ahora().date()
    return exports.respuesta_archivo(
        crud.obtenerTodasLasCirugias(db), "xlsx",
        f"Histórico completo de cirugías al {hoy:%d/%m/%Y}", f"cirugias_historico_completo_{hoy.isoformat()}",
    )
