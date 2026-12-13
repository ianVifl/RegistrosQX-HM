from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import config, crud, estadisticas, seguridad
from app.database import get_db
from app.schemas import EstadisticasOut

router = APIRouter(prefix="/estadisticas", tags=["estadísticas"], dependencies=[Depends(seguridad.editor)])


@router.get("", response_model=EstadisticasOut)
def del_anio(anio: int | None = Query(None, ge=2000, le=2100, description="Por defecto, el año actual"),
             db: Session = Depends(get_db)) -> dict:
    """Estadísticas de todas las cirugías del año (canceladas incluidas; el desglose por estatus las separa)."""
    anio = anio or config.ahora().year
    cirugias = crud.obtenerCirugiasPorRango(db, date(anio, 1, 1), date(anio, 12, 31))
    return estadisticas.del_anio(cirugias, anio)
