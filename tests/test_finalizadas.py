"""Hora de finalización, tiempo que las finalizadas siguen en el Dashboard y nota postquirúrgica."""
from datetime import datetime

from app import crud
from app.models import Cirugia
from tests.conftest import CIRUGIA


def _estatus(client, cid, estatus):
    return client.patch(f"/cirugias/{cid}/estatus", json={"estatus": estatus}).json()


# ---------- finalizadaEn ----------

def test_finalizar_a_mano_guarda_la_hora(client, crear):
    c = crear().json()
    assert c["finalizadaEn"] is None

    antes = datetime.now().replace(microsecond=0)
    f = _estatus(client, c["id"], "FINALIZADA")["finalizadaEn"]

    assert datetime.fromisoformat(f) >= antes.replace(second=0)


def test_al_dejar_de_estar_finalizada_se_borra(client, crear):
    c = crear().json()
    _estatus(client, c["id"], "FINALIZADA")
    assert _estatus(client, c["id"], "EN PROGRESO")["finalizadaEn"] is None


def test_editar_al_estatus_finalizada_tambien_la_guarda(client, crear):
    c = crear().json()
    r = client.put(f"/cirugias/{c['id']}", json={**CIRUGIA, "estatus": "FINALIZADA"}).json()
    assert r["finalizadaEn"] is not None


def test_editar_otra_cosa_no_cambia_la_hora_de_finalizacion(client, crear):
    c = crear().json()
    f = _estatus(client, c["id"], "FINALIZADA")["finalizadaEn"]

    r = client.put(f"/cirugias/{c['id']}", json={**CIRUGIA, "procedimiento": "Otro", "estatus": "FINALIZADA"}).json()

    assert r["finalizadaEn"] == f


def test_el_scheduler_guarda_la_hora_al_finalizar(db, crear, client):
    c = crear(fechaCirugia="2026-10-20T08:00", duracionEstimada=60).json()
    _estatus(client, c["id"], "EN PROGRESO")

    assert crud.finalizarVencidas(db, datetime(2026, 10, 20, 9, 30)) == 1
    db.expire_all()
    assert db.get(Cirugia, c["id"]).finalizadaEn is not None


def test_cancelar_borra_la_hora_de_finalizacion(client, crear):
    c = crear().json()
    _estatus(client, c["id"], "FINALIZADA")
    r = client.post(f"/cirugias/{c['id']}/cancelar", json={"motivo": "Se registró por error"}).json()
    assert r["finalizadaEn"] is None


# ---------- Configuración ----------

def test_permanencia_por_defecto_es_60_y_la_lee_cualquier_rol(sesion):
    assert sesion("tv").get("/configuracion").json() == {"permanenciaFinalizadasMin": 60}


def test_admin_y_capturista_cambian_la_permanencia(sesion):
    assert sesion("andrea").put("/configuracion", json={"permanenciaFinalizadasMin": 90}).status_code == 200
    assert sesion("admin").put("/configuracion", json={"permanenciaFinalizadasMin": 30}).status_code == 200
    assert sesion("tv").get("/configuracion").json()["permanenciaFinalizadasMin"] == 30


def test_visualizador_no_cambia_la_permanencia(sesion):
    assert sesion("tv").put("/configuracion", json={"permanenciaFinalizadasMin": 90}).status_code == 403


def test_permanencia_fuera_de_rango(client):
    assert client.put("/configuracion", json={"permanenciaFinalizadasMin": -1}).status_code == 422
    assert client.put("/configuracion", json={"permanenciaFinalizadasMin": 721}).status_code == 422


def test_cambio_de_permanencia_queda_en_la_bitacora(client):
    client.put("/configuracion", json={"permanenciaFinalizadasMin": 45})
    client.put("/configuracion", json={"permanenciaFinalizadasMin": 45})  # sin cambio: no deja rastro

    items = client.get("/bitacora").json()["items"]

    assert len(items) == 1
    assert (items[0]["entidad"], items[0]["resumen"]) == ("CONFIGURACION", "Minutos que se ven las finalizadas: 60 → 45")


# ---------- Nota postquirúrgica ----------

def test_nota_solo_en_finalizadas(client, crear):
    c = crear().json()
    r = client.put(f"/cirugias/{c['id']}/nota", json={"nota": "Sin complicaciones"})
    assert r.status_code == 409


def test_capturista_guarda_y_corrige_la_nota(sesion, crear, client):
    c = crear().json()
    _estatus(client, c["id"], "FINALIZADA")
    andrea = sesion("andrea")

    andrea.put(f"/cirugias/{c['id']}/nota", json={"nota": "  Sin complicaciones  "})
    r = andrea.put(f"/cirugias/{c['id']}/nota", json={"nota": "Sin complicaciones. Pasa a recuperación."})

    assert r.json()["notaPostquirurgica"] == "Sin complicaciones. Pasa a recuperación."
    resumenes = [m["resumen"] for m in client.get("/bitacora").json()["items"][:2]]
    assert resumenes == [
        "Nota postquirúrgica: Sin complicaciones → Sin complicaciones. Pasa a recuperación.",
        "Nota postquirúrgica: (vacío) → Sin complicaciones",
    ]


def test_nota_vacia_la_borra(client, crear):
    c = crear().json()
    _estatus(client, c["id"], "FINALIZADA")
    client.put(f"/cirugias/{c['id']}/nota", json={"nota": "Algo"})
    assert client.put(f"/cirugias/{c['id']}/nota", json={"nota": "   "}).json()["notaPostquirurgica"] is None


def test_visualizador_no_escribe_notas(sesion, crear, client):
    c = crear().json()
    _estatus(client, c["id"], "FINALIZADA")
    assert sesion("tv").put(f"/cirugias/{c['id']}/nota", json={"nota": "x"}).status_code == 403
