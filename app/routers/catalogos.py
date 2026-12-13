"""Catálogos de médicos y equipos. Todos los editores los leen (para el formulario); solo el admin los cambia."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import crud, seguridad
from app.database import get_db
from app.models import Equipo, Medico, Usuario
from app.schemas import ActivoUpdate, EquipoIn, EquipoOut, MedicoIn, MedicoOut


def _obtener(db: Session, modelo, objeto_id: int):
    objeto = db.get(modelo, objeto_id)
    if objeto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No se encontró el {'médico' if modelo is Medico else 'equipo'}")
    return objeto


def _no_repetido(db: Session, modelo, nombre: str, excluir_id: int | None = None) -> None:
    otro = crud.buscarPorNombre(db, modelo, nombre)
    if otro and otro.id != excluir_id:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Ya existe «{otro.nombre}» en el catálogo")


def _router(modelo, prefijo: str, entrada, salida) -> APIRouter:
    """Mismas cuatro operaciones para ambos catálogos: listar, crear, editar y activar/desactivar."""
    router = APIRouter(prefix=prefijo, tags=["catálogos"])

    @router.get("", response_model=list[salida], dependencies=[Depends(seguridad.editor)])
    def listar(db: Session = Depends(get_db)):
        """Activos primero. El formulario muestra solo los activos; el panel del admin, todos."""
        return crud.listarCatalogo(db, modelo)

    @router.post("", response_model=salida, status_code=status.HTTP_201_CREATED)
    def crear(datos: entrada, db: Session = Depends(get_db), admin: Usuario = Depends(seguridad.solo_admin)):
        _no_repetido(db, modelo, datos.nombre)
        return crud.crearEnCatalogo(db, modelo, admin, **datos.model_dump())

    @router.put("/{objeto_id}", response_model=salida)
    def editar(objeto_id: int, datos: entrada, db: Session = Depends(get_db),
               admin: Usuario = Depends(seguridad.solo_admin)):
        objeto = _obtener(db, modelo, objeto_id)
        _no_repetido(db, modelo, datos.nombre, excluir_id=objeto_id)
        return crud.actualizarEnCatalogo(db, objeto, admin, **datos.model_dump())

    @router.patch("/{objeto_id}/activo", response_model=salida)
    def cambiar_activo(objeto_id: int, datos: ActivoUpdate, db: Session = Depends(get_db),
                       admin: Usuario = Depends(seguridad.solo_admin)):
        objeto = _obtener(db, modelo, objeto_id)
        accion = "ACTIVAR" if datos.activo else "DESACTIVAR"
        return crud.actualizarEnCatalogo(db, objeto, admin, accion=accion, activo=datos.activo)

    return router


medicos = _router(Medico, "/medicos", MedicoIn, MedicoOut)
equipos = _router(Equipo, "/equipos", EquipoIn, EquipoOut)
