from datetime import datetime

import pytest

from app import crud, exports
from app.models import Cirugia
from tests.conftest import filas_xlsx

MOTIVO = {"motivo": "Paciente con fiebre"}


def _cancelar(client, id_, motivo=MOTIVO):
    return client.post(f"/cirugias/{id_}/cancelar", json=motivo)


# ---------- Cancelar ----------

def test_cancelar_guarda_estatus_y_motivo(client, crear):
    id_ = crear().json()["id"]

    r = _cancelar(client, id_, {"motivo": "  Paciente con fiebre  "})

    assert r.status_code == 200
    assert (r.json()["estatus"], r.json()["motivoCancelacion"]) == ("CANCELADA", "Paciente con fiebre")
    assert client.get(f"/cirugias/{id_}").json()["estatus"] == "CANCELADA"  # no se borra


@pytest.mark.parametrize("motivo", ["", "Fiebre", "  corto   ", "        ", "x" * 501])
def test_motivo_de_8_a_500_caracteres(client, crear, motivo):
    id_ = crear().json()["id"]
    assert _cancelar(client, id_, {"motivo": motivo}).status_code == 422


def test_motivo_es_obligatorio(client, crear):
    id_ = crear().json()["id"]
    assert client.post(f"/cirugias/{id_}/cancelar", json={}).status_code == 422


def test_no_se_cancela_dos_veces(client, crear):
    id_ = crear().json()["id"]
    _cancelar(client, id_)
    assert _cancelar(client, id_).status_code == 409


def test_se_puede_cancelar_una_finalizada(client, crear):
    # el scheduler finaliza por horario aunque la cirugía no haya sucedido
    id_ = crear().json()["id"]
    client.patch(f"/cirugias/{id_}/estatus", json={"estatus": "FINALIZADA"})
    assert _cancelar(client, id_).status_code == 200


def test_cancelada_es_de_solo_lectura(client, crear, base):
    id_ = crear().json()["id"]
    _cancelar(client, id_)

    assert client.put(f"/cirugias/{id_}", json={**base, "estatus": "PROGRAMADA", "edad": 50}).status_code == 409
    assert client.patch(f"/cirugias/{id_}/estatus", json={"estatus": "PROGRAMADA"}).status_code == 409


def test_cancelada_no_se_asigna_editando(client, crear, base):
    id_ = crear().json()["id"]
    assert client.put(f"/cirugias/{id_}", json={**base, "estatus": "CANCELADA"}).status_code == 422
    assert client.patch(f"/cirugias/{id_}/estatus", json={"estatus": "CANCELADA"}).status_code == 422


def test_cancelada_libera_el_quirofano(client, crear):
    id_ = crear().json()["id"]
    assert crear().status_code == 409  # mismo quirófano y hora

    _cancelar(client, id_)

    assert crear().status_code == 201


def test_scheduler_no_toca_canceladas(db, client, crear):
    id_ = crear(fechaCirugia="2026-10-20T09:00").json()["id"]
    _cancelar(client, id_)

    crud.activarProgramadas(db, datetime(2026, 10, 20, 9, 30))
    crud.finalizarVencidas(db, datetime(2026, 10, 20, 23, 0))

    assert client.get(f"/cirugias/{id_}").json()["estatus"] == "CANCELADA"


# ---------- Reactivar ----------

def test_reactivar_vuelve_a_programada_sin_motivo(sesion, client, crear):
    id_ = crear().json()["id"]
    _cancelar(client, id_)

    r = sesion("andrea").post(f"/cirugias/{id_}/reactivar")

    assert r.status_code == 200
    assert (r.json()["estatus"], r.json()["motivoCancelacion"]) == ("PROGRAMADA", None)


def test_solo_se_reactiva_una_cancelada(client, crear):
    id_ = crear().json()["id"]
    assert client.post(f"/cirugias/{id_}/reactivar").status_code == 409


def test_reactivar_en_horario_ya_ocupado_da_409(client, crear):
    id_ = crear().json()["id"]
    _cancelar(client, id_)
    crear(nombrePaciente="Otro paciente")  # ocupa el mismo quirófano y hora

    r = client.post(f"/cirugias/{id_}/reactivar")

    assert r.status_code == 409
    assert "Otro paciente" in r.json()["detail"]
    assert client.get(f"/cirugias/{id_}").json()["estatus"] == "CANCELADA"


# ---------- Reportes ----------

def _reporte(client):
    r = client.get("/reportes/exportar", params={"formato": "xlsx", "desde": "2026-10-20", "hasta": "2026-10-26"})
    return filas_xlsx(r.content)


def test_xlsx_siempre_lleva_la_columna_motivo(client, crear):
    crear()
    assert _reporte(client)[0]["Motivo de cancelación"] is None


def test_xlsx_con_canceladas_lleva_el_motivo(client, crear):
    crear(nombrePaciente="Sí sucedió")
    id_ = crear(nombrePaciente="Cancelada", quirofano="Quirófano 2").json()["id"]
    _cancelar(client, id_)

    motivos = {f["Paciente"]: f["Motivo de cancelación"] for f in _reporte(client)}

    assert motivos == {"Sí sucedió": None, "Cancelada": "Paciente con fiebre"}


def test_pdf_solo_lleva_motivo_si_hay_canceladas(client, crear, db):
    id_ = crear().json()["id"]
    cirugias = [db.get(Cirugia, id_)]
    assert exports.columnas_pdf(cirugias)[0] == exports.COLUMNAS_PDF

    _cancelar(client, id_)
    db.commit()  # cierra la transacción: con REPEATABLE READ seguiría viendo el estatus anterior

    columnas, anchos = exports.columnas_pdf(cirugias)
    assert columnas[-1][0] == "Motivo de cancelación"
    assert sum(anchos) <= 782 and len(anchos) == len(columnas)


def test_pdf_con_motivo(client, crear):
    id_ = crear().json()["id"]
    _cancelar(client, id_)

    r = client.get(f"/cirugias/{id_}/exportar", params={"formato": "pdf"})

    assert r.status_code == 200 and r.content.startswith(b"%PDF")
