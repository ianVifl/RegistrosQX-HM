from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Index, Integer, String, Table, Text, UniqueConstraint, true
from sqlalchemy.orm import relationship

from app import config
from app.database import Base
from app.schemas import PARTICULAR

UTF8 = {"mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}

# Tabla puente: una cirugía usa varios equipos y un equipo se usa en muchas cirugías.
cirugia_equipos = Table(
    "cirugia_equipos", Base.metadata,
    Column("cirugiaId", Integer, ForeignKey("cirugias.id", name="fk_cirugia_equipos_cirugia", ondelete="CASCADE"),
           primary_key=True),
    Column("equipoId", Integer, ForeignKey("equipos.id", name="fk_cirugia_equipos_equipo"), primary_key=True),
    **UTF8,
)


class Cirugia(Base):
    __tablename__ = "cirugias"
    __table_args__ = (Index("idx_fecha_cirugia", "fechaCirugia"), UTF8)

    id = Column(Integer, primary_key=True, index=True)
    nombrePaciente = Column(String(255), nullable=False)
    edad = Column(Integer, nullable=False)
    sexo = Column(String(10), nullable=False)
    fechaCirugia = Column(DateTime, nullable=False)
    procedimiento = Column(String(255), nullable=False)
    # Hora de México (APP_TZ) en el momento del alta. func.now() usaría la hora del servidor de BD, que puede estar en UTC.
    fechaDeRegistro = Column(DateTime, default=config.ahora, nullable=False)
    duracionEstimada = Column(Integer, nullable=False)
    # Nombre del cirujano. Desde el catálogo de médicos se copia del médico elegido (y se actualiza si el admin
    # lo renombra); las cirugías anteriores al catálogo solo tienen este texto y medicoId en NULL.
    cirujano = Column(String(150), nullable=False)
    medicoId = Column(Integer, ForeignKey("medicos.id", name="fk_cirugias_medico"), nullable=True)
    estatus = Column(String(30), nullable=False, default="PROGRAMADA", server_default="PROGRAMADA")
    quirofano = Column(String(50), nullable=False)
    aseguradora = Column(String(255), nullable=True, default=PARTICULAR)  # nombre de la aseguradora o "Particular"
    serviciosEspeciales = Column(Text, nullable=True)
    diagnostico = Column(Text, nullable=True)
    motivoCancelacion = Column(Text, nullable=True)  # solo mientras estatus = CANCELADA
    finalizadaEn = Column(DateTime, nullable=True)  # cuándo pasó a FINALIZADA; NULL si no lo está
    notaPostquirurgica = Column(Text, nullable=True)  # se captura cuando la cirugía está FINALIZADA
    creadoPorId = Column(Integer, ForeignKey("usuarios.id", name="fk_cirugias_creado_por"), nullable=True)
    actualizadoPorId = Column(Integer, ForeignKey("usuarios.id", name="fk_cirugias_actualizado_por"), nullable=True)
    actualizadoEn = Column(DateTime, nullable=True)

    # joined: el nombre llega en la misma consulta (un JOIN), no una consulta extra por cirugía
    creadoPor = relationship("Usuario", foreign_keys=[creadoPorId], lazy="joined")
    actualizadoPor = relationship("Usuario", foreign_keys=[actualizadoPorId], lazy="joined")
    medico = relationship("Medico", lazy="joined")
    # selectin: los equipos de todas las cirugías cargadas llegan en UNA consulta extra (un JOIN repetiría filas)
    equipos = relationship("Equipo", secondary=cirugia_equipos, lazy="selectin", order_by="Equipo.nombre")

    @property
    def capturista(self) -> str | None:
        """Nombre de quien registró la cirugía (el nombre actual de su cuenta)."""
        return self.creadoPor.nombre if self.creadoPor else None

    @property
    def especialidad(self) -> str | None:
        return self.medico.especialidad if self.medico else None

    @property
    def nombresEquipos(self) -> str | None:
        """"Arco en C, Torre de laparoscopía": para la bitácora y los reportes."""
        return ", ".join(e.nombre for e in self.equipos) or None


class Medico(Base):
    __tablename__ = "medicos"
    __table_args__ = (UniqueConstraint("nombre", name="uq_medicos_nombre"), UTF8)

    id = Column(Integer, primary_key=True)
    nombre = Column(String(150), nullable=False)
    especialidad = Column(String(150), nullable=False)
    activo = Column(Boolean, nullable=False, default=True, server_default=true())
    creadoEn = Column(DateTime, nullable=False)
    actualizadoEn = Column(DateTime, nullable=False)


class Equipo(Base):
    # Sin UNIQUE en nombre: un índice sobre 500 caracteres utf8mb4 (2000 bytes) rebasa el límite de 767 bytes
    # de las tablas InnoDB con formato COMPACT. La app revisa que no se repita.
    __tablename__ = "equipos"
    __table_args__ = (UTF8,)

    id = Column(Integer, primary_key=True)
    nombre = Column(String(500), nullable=False)
    activo = Column(Boolean, nullable=False, default=True, server_default=true())
    creadoEn = Column(DateTime, nullable=False)
    actualizadoEn = Column(DateTime, nullable=False)


class Configuracion(Base):
    """Ajustes compartidos por todas las pantallas (clave/valor). Si falta una clave, se usa su valor por defecto."""
    __tablename__ = "configuracion"
    __table_args__ = (UTF8,)

    clave = Column(String(50), primary_key=True)
    valor = Column(String(255), nullable=False)


class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (UniqueConstraint("usuario", name="uq_usuarios_usuario"), UTF8)

    id = Column(Integer, primary_key=True)
    usuario = Column(String(50), nullable=False)
    nombre = Column(String(150), nullable=False)
    passwordHash = Column(String(255), nullable=False)
    rol = Column(String(20), nullable=False)
    activo = Column(Boolean, nullable=False, default=True, server_default=true())
    creadoEn = Column(DateTime, nullable=False)
    actualizadoEn = Column(DateTime, nullable=False)


class Bitacora(Base):
    __tablename__ = "bitacora"
    __table_args__ = (Index("idx_bitacora_fecha", "fecha"), UTF8)

    id = Column(Integer, primary_key=True)
    fecha = Column(DateTime, nullable=False)
    usuarioId = Column(Integer, ForeignKey("usuarios.id", name="fk_bitacora_usuario"), nullable=True)  # NULL = sistema (scheduler)
    usuarioNombre = Column(String(150), nullable=False)
    usuarioRol = Column(String(20), nullable=False)
    accion = Column(String(30), nullable=False)
    entidad = Column(String(30), nullable=False)
    entidadId = Column(Integer, nullable=True)
    detalle = Column(JSON, nullable=True)
