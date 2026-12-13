"""Las migraciones nuevas, contra la BD de tests: bajan, suben y respetan los datos existentes."""
from datetime import datetime

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.database import engine
from tests.conftest import RAIZ

ALEMBIC = Config(str(RAIZ / "alembic.ini"))
ANTES_DE_LOS_CAMBIOS = "6592a85a430e"


def _insertar(conn, aseguradora):
    conn.execute(text(
        "INSERT INTO cirugias (nombrePaciente, edad, sexo, fechaCirugia, procedimiento, fechaDeRegistro, "
        "duracionEstimada, cirujano, estatus, quirofano, aseguradora) VALUES "
        "('P', 30, 'FEMENINO', :f, 'X', :f, 60, 'Dr. Texto', 'FINALIZADA', 'Quirófano 1', :a)"
    ), {"f": datetime(2026, 10, 20, 9, 0), "a": aseguradora})


def test_bajar_y_subir_conserva_los_datos_y_normaliza_aseguradoras():
    command.downgrade(ALEMBIC, ANTES_DE_LOS_CAMBIOS)
    try:
        with engine.begin() as conn:
            for valor in ("No", "", None, "sin aseguradora", "GNP"):
                _insertar(conn, valor)
    finally:
        command.upgrade(ALEMBIC, "head")  # pase lo que pase, la BD de tests vuelve a la última versión

    with engine.connect() as conn:
        filas = conn.execute(text(
            "SELECT aseguradora, cirujano, medicoId, finalizadaEn, notaPostquirurgica FROM cirugias ORDER BY id"
        )).all()

    assert [f.aseguradora for f in filas] == ["Particular"] * 4 + ["GNP"]
    # Lo demás no se toca: el cirujano sigue como texto y las columnas nuevas quedan vacías
    assert {(f.cirujano, f.medicoId, f.finalizadaEn, f.notaPostquirurgica) for f in filas} == {("Dr. Texto", None, None, None)}
