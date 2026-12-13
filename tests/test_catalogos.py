"""Catálogos de médicos y equipos, y su uso al registrar y editar cirugías."""
from datetime import datetime

import pytest
from sqlalchemy import text

from app.database import engine
from tests.conftest import CIRUGIA, CIRUJANO, medico_id

CATALOGOS = [
    ("/medicos", {"nombre": "Dr. Roberto Gómez", "especialidad": "Traumatología"}),
    ("/equipos", {"nombre": "Arco en C (fluoroscopio portátil del área de urgencias)"}),
]


# ---------- Permisos y alta ----------

@pytest.mark.parametrize("ruta, datos", CATALOGOS)
def test_solo_el_admin_modifica_los_catalogos(sesion, ruta, datos):
    assert sesion("andrea").post(ruta, json=datos).status_code == 403
    assert sesion("tv").post(ruta, json=datos).status_code == 403
    assert sesion("admin").post(ruta, json=datos).status_code == 201


@pytest.mark.parametrize("ruta, datos", CATALOGOS)
def test_capturista_lee_los_catalogos_y_el_visualizador_no(sesion, ruta, datos):
    sesion("admin").post(ruta, json=datos)
    assert sesion("andrea").get(ruta).status_code == 200
    assert sesion("tv").get(ruta).status_code == 403


@pytest.mark.parametrize("ruta, datos", CATALOGOS)
def test_no_permite_nombres_repetidos_ignorando_mayusculas_y_acentos(client, ruta, datos):
    client.post(ruta, json=datos)
    r = client.post(ruta, json={**datos, "nombre": datos["nombre"].upper().replace("Ó", "O")})
    assert r.status_code == 409


def test_alta_de_medico_limpia_espacios(client):
    r = client.post("/medicos", json={"nombre": "  Dr.   Luis  Ortega ", "especialidad": " Urología "})
    assert (r.json()["nombre"], r.json()["especialidad"], r.json()["activo"]) == ("Dr. Luis Ortega", "Urología", True)


def test_medico_exige_especialidad(client):
    assert client.post("/medicos", json={"nombre": "Dr. Sin Especialidad", "especialidad": " "}).status_code == 422


def test_desactivar_y_reactivar(client):
    equipo = client.post("/equipos", json=CATALOGOS[1][1]).json()

    assert client.patch(f"/equipos/{equipo['id']}/activo", json={"activo": False}).json()["activo"] is False
    assert client.patch(f"/equipos/{equipo['id']}/activo", json={"activo": True}).json()["activo"] is True


def test_cambios_de_catalogo_quedan_en_la_bitacora(client):
    medico = client.post("/medicos", json=CATALOGOS[0][1]).json()
    client.put(f"/medicos/{medico['id']}", json={"nombre": "Dr. Roberto Gómez", "especialidad": "Ortopedia"})
    client.patch(f"/medicos/{medico['id']}/activo", json={"activo": False})

    items = client.get("/bitacora").json()["items"]
    movimientos = [(m["accion"], m["entidad"]) for m in items if m["entidadId"] == medico["id"]]

    assert movimientos == [("DESACTIVAR", "MEDICO"), ("EDITAR", "MEDICO"), ("CREAR", "MEDICO")]
    assert "Especialidad: Traumatología → Ortopedia" in items[1]["resumen"]


# ---------- Médico en la cirugía ----------

def test_la_cirugia_guarda_el_medico_y_su_especialidad(crear):
    c = crear().json()
    assert (c["medicoId"], c["cirujano"], c["especialidad"]) == (1, CIRUJANO, "Cirugía general")


def test_no_se_puede_registrar_con_medico_inexistente(crear):
    assert crear(medicoId=999).status_code == 400


def test_no_se_puede_registrar_con_medico_dado_de_baja(crear):
    baja = medico_id("Dr. Jubilado", activo=False)
    r = crear(medicoId=baja)
    assert r.status_code == 400
    assert "Dr. Jubilado" in r.json()["detail"]


def test_una_cirugia_conserva_a_su_medico_aunque_lo_den_de_baja(client, crear):
    c = crear().json()
    client.patch("/medicos/1/activo", json={"activo": False})

    r = client.put(f"/cirugias/{c['id']}", json={**CIRUGIA, "procedimiento": "Otro", "estatus": "PROGRAMADA"})

    assert r.status_code == 200


def test_renombrar_al_medico_corrige_sus_cirugias(client, crear):
    c = crear().json()
    client.put("/medicos/1", json={"nombre": "Dra. Sofía Martínez Ruiz", "especialidad": "Cirugía general"})

    assert client.get(f"/cirugias/{c['id']}").json()["cirujano"] == "Dra. Sofía Martínez Ruiz"
    assert client.get("/cirugias/buscar", params={"q": "Martínez Ruiz"}).json()["total"] == 1


def _cirugia_anterior_al_catalogo() -> int:
    """Una fila como las que ya existen en producción: cirujano como texto, sin médico."""
    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO cirugias (nombrePaciente, edad, sexo, fechaCirugia, procedimiento, fechaDeRegistro, "
            "duracionEstimada, cirujano, estatus, quirofano, aseguradora) VALUES "
            "('Paciente Viejo', 50, 'MASCULINO', :f, 'Hernioplastia', :f, 60, 'Dr. Texto Libre', 'PROGRAMADA', "
            "'Quirófano 3', 'Particular')"
        ), {"f": datetime(2026, 10, 20, 7, 0)})
        return conn.execute(text("SELECT MAX(id) FROM cirugias")).scalar()


def test_cirugia_anterior_al_catalogo_conserva_su_cirujano_al_editarla(client):
    cid = _cirugia_anterior_al_catalogo()
    datos = {**CIRUGIA, "medicoId": None, "quirofano": "Quirófano 3", "fechaCirugia": "2026-10-20T07:00",
             "duracionEstimada": 60, "procedimiento": "Hernioplastia inguinal", "estatus": "PROGRAMADA"}

    c = client.put(f"/cirugias/{cid}", json=datos).json()

    assert (c["cirujano"], c["medicoId"], c["especialidad"], c["procedimiento"]) == \
        ("Dr. Texto Libre", None, None, "Hernioplastia inguinal")


def test_cirugia_anterior_al_catalogo_puede_pasar_a_un_medico(client):
    cid = _cirugia_anterior_al_catalogo()
    datos = {**CIRUGIA, "quirofano": "Quirófano 3", "fechaCirugia": "2026-10-20T07:00", "duracionEstimada": 60,
             "estatus": "PROGRAMADA"}
    assert client.put(f"/cirugias/{cid}", json=datos).json()["cirujano"] == CIRUJANO


def test_una_cirugia_con_medico_no_puede_quedarse_sin_el(client, crear):
    c = crear().json()
    r = client.put(f"/cirugias/{c['id']}", json={**CIRUGIA, "medicoId": None, "estatus": "PROGRAMADA"})
    assert r.status_code == 400


# ---------- Equipos en la cirugía ----------

def _equipo(client, nombre: str) -> int:
    return client.post("/equipos", json={"nombre": nombre}).json()["id"]


def test_varios_equipos_al_registrar_ordenados_por_nombre(client, crear):
    torre, arco = _equipo(client, "Torre de laparoscopía"), _equipo(client, "Arco en C")

    c = crear(equipoIds=[torre, arco, torre]).json()  # el repetido se ignora

    assert [e["nombre"] for e in c["equipos"]] == ["Arco en C", "Torre de laparoscopía"]


def test_editar_agrega_y_quita_equipos_y_lo_registra(client, crear):
    torre, arco, laser = (_equipo(client, n) for n in ("Torre de laparoscopía", "Arco en C", "Láser"))
    c = crear(equipoIds=[torre, arco]).json()

    r = client.put(f"/cirugias/{c['id']}", json={**CIRUGIA, "equipoIds": [arco, laser], "estatus": "PROGRAMADA"})

    assert [e["nombre"] for e in r.json()["equipos"]] == ["Arco en C", "Láser"]
    resumen = client.get("/bitacora").json()["items"][0]["resumen"]
    assert resumen == "Equipos: Arco en C, Torre de laparoscopía → Arco en C, Láser"


def test_no_se_puede_elegir_un_equipo_dado_de_baja(client, crear):
    arco = _equipo(client, "Arco en C")
    client.patch(f"/equipos/{arco}/activo", json={"activo": False})

    r = crear(equipoIds=[arco])

    assert r.status_code == 400
    assert "Arco en C" in r.json()["detail"]


def test_una_cirugia_conserva_un_equipo_dado_de_baja(client, crear):
    arco = _equipo(client, "Arco en C")
    c = crear(equipoIds=[arco]).json()
    client.patch(f"/equipos/{arco}/activo", json={"activo": False})

    r = client.put(f"/cirugias/{c['id']}", json={**CIRUGIA, "equipoIds": [arco], "estatus": "PROGRAMADA"})

    assert r.status_code == 200


def test_equipo_inexistente(crear):
    assert crear(equipoIds=[999]).status_code == 400
