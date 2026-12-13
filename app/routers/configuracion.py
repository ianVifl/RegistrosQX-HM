from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from app import crud, seguridad
from app.database import get_db
from app.models import Usuario
from app.realtime import manager
from app.schemas import ConfiguracionIn, ConfiguracionOut

router = APIRouter(prefix="/configuracion", tags=["configuración"])


@router.get("", response_model=ConfiguracionOut, dependencies=[Depends(seguridad.cualquier_rol)])
def obtener(db: Session = Depends(get_db)) -> dict:
    """Todos los roles la leen: la pantalla del Visualizador también decide cuánto tiempo ver las finalizadas."""
    return {"permanenciaFinalizadasMin": crud.obtenerPermanencia(db)}


@router.put("", response_model=ConfiguracionOut)
def guardar(datos: ConfiguracionIn, background: BackgroundTasks, db: Session = Depends(get_db),
            usuario: Usuario = Depends(seguridad.editor)) -> dict:
    minutos = crud.guardarPermanencia(db, datos.permanenciaFinalizadasMin, autor=usuario)
    background.add_task(manager.broadcast, "cambio")  # las demás pantallas se repintan con el nuevo tiempo
    return {"permanenciaFinalizadasMin": minutos}
