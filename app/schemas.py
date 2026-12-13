from datetime import datetime, timedelta
from enum import Enum
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator


CANCELADA = "CANCELADA"
FINALIZADA = "FINALIZADA"
PARTICULAR = "Particular"
# "No" y "Sin aseguradora" son los valores que se guardaban antes para "sin aseguradora"
_SIN_ASEGURADORA = {"", "no", "particular", "sin aseguradora"}


def es_particular(aseguradora: str | None) -> bool:
    return (aseguradora or "").strip().lower() in _SIN_ASEGURADORA


def normalizar_aseguradora(aseguradora: str | None) -> str:
    """El nombre de la aseguradora, o "Particular" si no tiene (también para los registros viejos con "No")."""
    return PARTICULAR if es_particular(aseguradora) else aseguradora.strip()


class EstatusCirugia(str, Enum):
    """Estatus que se pueden asignar al editar. CANCELADA no está: solo se llega con /cancelar, que exige motivo."""
    PROGRAMADA = "PROGRAMADA"
    EN_PROGRESO = "EN PROGRESO"
    FINALIZADA = "FINALIZADA"


class Sexo(str, Enum):
    FEMENINO = "FEMENINO"
    MASCULINO = "MASCULINO"


def _texto_opcional(v):
    """Quita espacios en los extremos; vacío equivale a no capturado (NULL)."""
    return (v.strip() or None) if isinstance(v, str) else v


class CirugiaBase(BaseModel):
    nombrePaciente: str = Field(min_length=1, max_length=255)
    edad: int = Field(ge=0, le=120)
    sexo: Sexo
    fechaCirugia: datetime
    procedimiento: str = Field(min_length=1, max_length=255)
    duracionEstimada: int = Field(gt=0, le=720, multiple_of=30)
    quirofano: str = Field(min_length=1, max_length=50)
    aseguradora: str | None = Field(default=PARTICULAR, max_length=255)
    serviciosEspeciales: str | None = None
    diagnostico: str | None = None
    equipoIds: list[int] = Field(default_factory=list, max_length=50)

    model_config = ConfigDict(use_enum_values=True)

    @field_validator("equipoIds", mode="after")
    @classmethod
    def sin_repetidos(cls, v):
        return list(dict.fromkeys(v))

    @field_validator(
        "nombrePaciente", "procedimiento", "quirofano",
        "aseguradora", "serviciosEspeciales", "diagnostico",
        mode="before",
    )
    @classmethod
    def limpiar_espacios(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("aseguradora", mode="after")
    @classmethod
    def aseguradora_o_particular(cls, v):
        return normalizar_aseguradora(v)

    @field_validator("serviciosEspeciales", "diagnostico", mode="after")
    @classmethod
    def vacio_a_nulo(cls, v):
        return v or None


class CirugiaCreate(CirugiaBase):
    medicoId: int  # lista cerrada: solo médicos del catálogo


class CirugiaUpdate(CirugiaBase):
    # None solo se acepta en cirugías anteriores al catálogo: conservan el cirujano que tenían como texto.
    medicoId: int | None = None
    estatus: EstatusCirugia


class NotaIn(BaseModel):
    nota: str | None = Field(default=None, max_length=5000)

    @field_validator("nota", mode="before")
    @classmethod
    def limpiar(cls, v):
        return _texto_opcional(v)


class EstatusUpdate(BaseModel):
    estatus: EstatusCirugia
    model_config = ConfigDict(use_enum_values=True)


class CancelarIn(BaseModel):
    motivo: str = Field(min_length=8, max_length=500)

    @field_validator("motivo", mode="before")
    @classmethod
    def limpiar_espacios(cls, v):
        return v.strip() if isinstance(v, str) else v  # "        " no cuenta como 8 caracteres


class EquipoMin(BaseModel):
    id: int
    nombre: str

    model_config = ConfigDict(from_attributes=True)


class CirugiaOut(BaseModel):
    id: int
    nombrePaciente: str | None = None
    edad: int
    sexo: str
    fechaCirugia: datetime
    procedimiento: str
    duracionEstimada: int
    cirujano: str
    medicoId: int | None = None
    especialidad: str | None = None
    estatus: str
    quirofano: str
    aseguradora: str = PARTICULAR
    serviciosEspeciales: str | None = None
    diagnostico: str | None = None
    motivoCancelacion: str | None = None
    finalizadaEn: datetime | None = None
    notaPostquirurgica: str | None = None
    equipos: list[EquipoMin] = []
    fechaDeRegistro: datetime
    capturista: str | None = None  # nombre de quien la registró

    model_config = ConfigDict(from_attributes=True)

    @field_validator("aseguradora", mode="before")
    @classmethod
    def aseguradora_o_particular(cls, v):
        return normalizar_aseguradora(v)

    @computed_field
    @property
    def fechaFinEstimada(self) -> datetime:
        return self.fechaCirugia + timedelta(minutes=self.duracionEstimada)


# ---------- Usuarios y sesión ----------

class Rol(str, Enum):
    ADMIN = "ADMIN"
    CAPTURISTA = "CAPTURISTA"
    VISUALIZADOR = "VISUALIZADOR"


Password = Annotated[str, Field(min_length=8, max_length=128)]


class LoginIn(BaseModel):
    usuario: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class UsuarioOut(BaseModel):
    id: int
    usuario: str
    nombre: str
    rol: str
    activo: bool
    creadoEn: datetime
    actualizadoEn: datetime

    model_config = ConfigDict(from_attributes=True)


class UsuarioUpdate(BaseModel):
    nombre: str = Field(min_length=1, max_length=150)
    rol: Rol

    model_config = ConfigDict(use_enum_values=True)

    @field_validator("nombre", mode="before")
    @classmethod
    def limpiar_espacios(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v


class UsuarioCreate(UsuarioUpdate):
    # Letras, números, punto, guion y guion bajo: se teclea en el login, sin espacios ni acentos
    usuario: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9._-]+$")
    password: Password


class ActivoUpdate(BaseModel):
    activo: bool


class PasswordUpdate(BaseModel):
    password: Password


# ---------- Catálogos (médicos y equipos) ----------

class MedicoIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=150)
    especialidad: str = Field(min_length=1, max_length=150)

    @field_validator("nombre", "especialidad", mode="before")
    @classmethod
    def limpiar_espacios(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v


class MedicoOut(BaseModel):
    id: int
    nombre: str
    especialidad: str
    activo: bool

    model_config = ConfigDict(from_attributes=True)


class EquipoIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=500)  # largo: admite aclaraciones entre paréntesis

    @field_validator("nombre", mode="before")
    @classmethod
    def limpiar_espacios(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v


class EquipoOut(BaseModel):
    id: int
    nombre: str
    activo: bool

    model_config = ConfigDict(from_attributes=True)


# ---------- Configuración ----------

class ConfiguracionOut(BaseModel):
    permanenciaFinalizadasMin: int


class ConfiguracionIn(BaseModel):
    # 0 = las finalizadas no se muestran en el Dashboard; máximo 12 horas
    permanenciaFinalizadasMin: int = Field(ge=0, le=720)


# ---------- Paginación y bitácora ----------

T = TypeVar("T")


class Pagina(BaseModel, Generic[T]):
    items: list[T]
    total: int
    pagina: int
    tamano: int
    paginas: int


class BitacoraOut(BaseModel):
    id: int
    fecha: datetime
    autor: str  # "capturista:Andrea_Villanueva" o "sistema"
    accion: str
    entidad: str
    entidadId: int | None
    detalle: dict | None
    resumen: str


# ---------- Estadísticas ----------

class Conteo(BaseModel):
    nombre: str
    total: int


class ConteoMes(BaseModel):
    mes: int  # 1 a 12
    nombre: str
    total: int


class Lideres(BaseModel):
    """Los que tienen el máximo (puede haber empate)."""
    nombres: list[str]
    total: int


class EstadisticasOut(BaseModel):
    anio: int
    total: int
    particulares: int
    conAseguradora: int
    aseguradoraTop: Lideres | None
    porEstatus: list[Conteo]
    porAseguradora: list[Conteo]
    topCirujanos: list[Conteo]
    porEspecialidad: list[Conteo]
    porEquipo: list[Conteo]
    porMes: list[ConteoMes]
