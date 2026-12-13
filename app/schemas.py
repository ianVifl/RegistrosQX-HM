from datetime import datetime, timedelta
from enum import Enum
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator


CANCELADA = "CANCELADA"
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


class CirugiaBase(BaseModel):
    nombrePaciente: str = Field(min_length=1, max_length=255)
    edad: int = Field(ge=0, le=120)
    sexo: Sexo
    fechaCirugia: datetime
    procedimiento: str = Field(min_length=1, max_length=255)
    duracionEstimada: int = Field(gt=0, le=720, multiple_of=30)
    cirujano: str = Field(min_length=1, max_length=150)
    quirofano: str = Field(min_length=1, max_length=50)
    aseguradora: str | None = Field(default=PARTICULAR, max_length=255)
    serviciosEspeciales: str | None = None
    diagnostico: str | None = None

    model_config = ConfigDict(use_enum_values=True)

    @field_validator(
        "nombrePaciente", "procedimiento", "cirujano", "quirofano",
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
    pass


class CirugiaUpdate(CirugiaBase):
    estatus: EstatusCirugia


class EstatusUpdate(BaseModel):
    estatus: EstatusCirugia
    model_config = ConfigDict(use_enum_values=True)


class CancelarIn(BaseModel):
    motivo: str = Field(min_length=8, max_length=500)

    @field_validator("motivo", mode="before")
    @classmethod
    def limpiar_espacios(cls, v):
        return v.strip() if isinstance(v, str) else v  # "        " no cuenta como 8 caracteres


class CirugiaOut(BaseModel):
    id: int
    nombrePaciente: str | None = None
    edad: int
    sexo: str
    fechaCirugia: datetime
    procedimiento: str
    duracionEstimada: int
    cirujano: str
    estatus: str
    quirofano: str
    aseguradora: str = PARTICULAR
    serviciosEspeciales: str | None = None
    diagnostico: str | None = None
    motivoCancelacion: str | None = None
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
    porMes: list[ConteoMes]
