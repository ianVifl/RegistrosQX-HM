from datetime import date, datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app import crud, exports, models, seguridad
from app.config import TZ
from app.database import get_db
from app.realtime import manager
from app.schemas import (
    CANCELADA, FINALIZADA, CancelarIn, CirugiaCreate, CirugiaOut, CirugiaUpdate, EstatusUpdate, NotaIn, Pagina,
)
from app.validaciones import validar_rango

router = APIRouter(prefix="/cirugias", tags=["cirugias"])


def _no_encontrada() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "No se encontró la cirugía")


def _obtener(db: Session, cirugia_id: int) -> models.Cirugia:
    cirugia = crud.obtenerRegistroCirugiaPorId(db, cirugia_id)
    if cirugia is None:
        raise _no_encontrada()
    return cirugia


def _no_cancelada(cirugia: models.Cirugia) -> None:
    """Una cancelada es de solo lectura hasta reactivarla: no se editan datos de algo que no sucedió."""
    if cirugia.estatus == CANCELADA:
        raise HTTPException(status.HTTP_409_CONFLICT, "La cirugía está cancelada; reactívala para modificarla")


def _validar_traslape(db: Session, datos: CirugiaCreate, excluir_id: int | None = None) -> None:
    if getattr(datos, "estatus", None) == "FINALIZADA":
        return
    choque = crud.buscarTraslape(db, datos.quirofano, datos.fechaCirugia, datos.duracionEstimada, excluir_id)
    if choque:
        fin = choque.fechaCirugia + timedelta(minutes=choque.duracionEstimada)
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"{datos.quirofano} ya tiene una cirugía de {choque.fechaCirugia:%H:%M} a {fin:%H:%M} "
            f"({choque.nombrePaciente})",
        )


def _medico(db: Session, medico_id: int | None, actual: models.Cirugia | None = None) -> models.Medico | None:
    """El médico elegido, que debe estar activo en el catálogo.

    Excepciones para no obligar a cambiar lo que ya estaba: una cirugía puede conservar a su médico aunque
    después lo hayan desactivado, y una anterior al catálogo (sin médico) puede seguir sin él (devuelve None).
    """
    if medico_id is None:
        if actual is not None and actual.medicoId is None:
            return None
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Selecciona un médico del catálogo")
    medico = db.get(models.Medico, medico_id)
    if medico is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "El médico seleccionado no existe")
    if not medico.activo and (actual is None or actual.medicoId != medico.id):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{medico.nombre} está dado de baja; elige otro médico")
    return medico


def _equipos(db: Session, ids: list[int], actual: models.Cirugia | None = None) -> list[models.Equipo]:
    """Los equipos elegidos, ordenados por nombre. Mismas reglas que el médico: activos, salvo los que ya tenía."""
    if not ids:
        return []
    equipos = db.query(models.Equipo).filter(models.Equipo.id.in_(ids)).order_by(models.Equipo.nombre).all()
    if len(equipos) != len(ids):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Alguno de los equipos seleccionados no existe")
    ya_tenia = {e.id for e in actual.equipos} if actual else set()
    baja = [e.nombre for e in equipos if not e.activo and e.id not in ya_tenia]
    if baja:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Equipo dado de baja: {', '.join(baja)}")
    return equipos


def _campos(datos, db: Session, actual: models.Cirugia | None = None) -> dict:
    """Los datos del formulario con el médico y los equipos ya resueltos a objetos."""
    campos = datos.model_dump(exclude={"medicoId", "equipoIds"})
    return {**campos, "medico": _medico(db, datos.medicoId, actual), "equipos": _equipos(db, datos.equipoIds, actual)}


@router.post("", response_model=CirugiaOut, status_code=status.HTTP_201_CREATED)
def crear_cirugia(
    datos: CirugiaCreate,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: models.Usuario = Depends(seguridad.editor),
) -> models.Cirugia:
    campos = _campos(datos, db)
    _validar_traslape(db, datos)
    cirugia = crud.crearRegistroCirugia(db, **campos, autor=usuario)
    background.add_task(manager.broadcast, "cambio")
    return cirugia


@router.get("", response_model=list[CirugiaOut], dependencies=[Depends(seguridad.cualquier_rol)])
def listar_cirugias(
    fecha: date | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    db: Session = Depends(get_db),
) -> list[models.Cirugia]:
    """Un día (`fecha`, por defecto hoy) o un rango (`desde` + `hasta`, ambos incluidos)."""
    if desde or hasta:
        if not (desde and hasta):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Indica 'desde' y 'hasta'")
        validar_rango(desde, hasta)
        return crud.obtenerCirugiasPorRango(db, desde, hasta)
    return crud.obtenerCirugiasPorFecha(db, fecha or datetime.now(TZ).date())


@router.get("/buscar", response_model=Pagina[CirugiaOut], dependencies=[Depends(seguridad.editor)])
def buscar_cirugias(
    q: str = Query(min_length=2, max_length=100, description="Nombre del paciente o del cirujano"),
    pagina: int = Query(1, ge=1),
    tamano: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    """Busca en todo el historial, de la cirugía más reciente a la más antigua."""
    return crud.buscarCirugias(db, q.strip(), pagina, tamano)


@router.get("/aseguradoras", response_model=list[str], dependencies=[Depends(seguridad.editor)])
def listar_aseguradoras(db: Session = Depends(get_db)) -> list[str]:
    """Aseguradoras ya usadas, para sugerirlas en el formulario y evitar variantes del mismo nombre."""
    return crud.aseguradorasUsadas(db)


# Las rutas fijas (/buscar, /aseguradoras) van antes de /{cirugia_id}: si no, FastAPI intentaría convertirlas en id.
@router.get("/{cirugia_id}", response_model=CirugiaOut, dependencies=[Depends(seguridad.cualquier_rol)])
def obtener_cirugia(cirugia_id: int, db: Session = Depends(get_db)) -> models.Cirugia:
    return _obtener(db, cirugia_id)


@router.put("/{cirugia_id}", response_model=CirugiaOut)
def modificar_cirugia(
    cirugia_id: int,
    datos: CirugiaUpdate,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: models.Usuario = Depends(seguridad.editor),
) -> models.Cirugia:
    actual = _obtener(db, cirugia_id)
    _no_cancelada(actual)
    campos = _campos(datos, db, actual)
    _validar_traslape(db, datos, excluir_id=cirugia_id)
    cirugia = crud.modificarRegistroCirugia(db, cirugia_id, **campos, autor=usuario)
    background.add_task(manager.broadcast, "cambio")
    return cirugia


@router.patch("/{cirugia_id}/estatus", response_model=CirugiaOut)
def cambiar_estatus(
    cirugia_id: int,
    datos: EstatusUpdate,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: models.Usuario = Depends(seguridad.editor),
) -> models.Cirugia:
    _no_cancelada(_obtener(db, cirugia_id))
    cirugia = crud.cambiarEstatusCirugia(db, cirugia_id, datos.estatus, autor=usuario)
    background.add_task(manager.broadcast, "cambio")
    return cirugia


@router.put("/{cirugia_id}/nota", response_model=CirugiaOut)
def guardar_nota(
    cirugia_id: int,
    datos: NotaIn,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: models.Usuario = Depends(seguridad.editor),
) -> models.Cirugia:
    """Nota postquirúrgica: solo en cirugías finalizadas. Vacía la borra."""
    cirugia = _obtener(db, cirugia_id)
    if cirugia.estatus != FINALIZADA:
        raise HTTPException(status.HTTP_409_CONFLICT, "La nota postquirúrgica solo se captura en cirugías finalizadas")
    cirugia = crud.guardarNota(db, cirugia, datos.nota, autor=usuario)
    background.add_task(manager.broadcast, "cambio")
    return cirugia


@router.post("/{cirugia_id}/cancelar", response_model=CirugiaOut)
def cancelar_cirugia(
    cirugia_id: int,
    datos: CancelarIn,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: models.Usuario = Depends(seguridad.editor),
) -> models.Cirugia:
    """Las cirugías no se eliminan: se cancelan con motivo y siguen apareciendo en los reportes."""
    cirugia = _obtener(db, cirugia_id)
    if cirugia.estatus == CANCELADA:
        raise HTTPException(status.HTTP_409_CONFLICT, "La cirugía ya está cancelada")
    cirugia = crud.cancelarCirugia(db, cirugia, datos.motivo, autor=usuario)
    background.add_task(manager.broadcast, "cambio")
    return cirugia


@router.post("/{cirugia_id}/reactivar", response_model=CirugiaOut)
def reactivar_cirugia(
    cirugia_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: models.Usuario = Depends(seguridad.editor),
) -> models.Cirugia:
    cirugia = _obtener(db, cirugia_id)
    if cirugia.estatus != CANCELADA:
        raise HTTPException(status.HTTP_409_CONFLICT, "Solo se puede reactivar una cirugía cancelada")
    _validar_traslape(db, cirugia, excluir_id=cirugia.id)  # mientras estuvo cancelada, alguien pudo ocupar su horario
    cirugia = crud.reactivarCirugia(db, cirugia, autor=usuario)
    background.add_task(manager.broadcast, "cambio")
    return cirugia


@router.get("/{cirugia_id}/exportar")
def exportar_cirugia(
    cirugia_id: int,
    formato: str = Depends(seguridad.formato_permitido),
    db: Session = Depends(get_db),
) -> Response:
    cirugia = _obtener(db, cirugia_id)
    return exports.respuesta_archivo(
        [cirugia], formato, f"Cirugía de {cirugia.nombrePaciente}", f"cirugia_{cirugia.id}"
    )
