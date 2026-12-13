import pytest


def _stats(client, **params):
    return client.get("/estadisticas", params={"anio": 2026, **params}).json()


def test_totales_aseguradoras_y_meses(client, crear):
    crear(aseguradora="GNP", fechaCirugia="2026-03-10T09:00")
    crear(aseguradora="GNP", fechaCirugia="2026-03-11T09:00")
    crear(aseguradora="AXA", fechaCirugia="2026-10-20T09:00")
    crear(aseguradora="No", fechaCirugia="2026-10-21T09:00")
    crear(fechaCirugia="2025-12-31T09:00")  # otro año: no cuenta

    s = _stats(client)

    assert (s["anio"], s["total"], s["particulares"], s["conAseguradora"]) == (2026, 4, 1, 3)
    assert s["aseguradoraTop"] == {"nombres": ["GNP"], "total": 2}
    assert s["porAseguradora"] == [{"nombre": "GNP", "total": 2}, {"nombre": "AXA", "total": 1}]
    assert len(s["porMes"]) == 12
    assert [m["total"] for m in s["porMes"]][2] == 2 and s["porMes"][9] == {"mes": 10, "nombre": "Octubre", "total": 2}


def test_empate_en_aseguradora_top(client, crear):
    crear(aseguradora="GNP")
    crear(aseguradora="AXA", quirofano="Quirófano 2")
    assert _stats(client)["aseguradoraTop"] == {"nombres": ["AXA", "GNP"], "total": 1}


def test_top_5_cirujanos(client, crear):
    for i, (cirujano, veces) in enumerate([("Dr. A", 3), ("Dr. B", 1), ("Dr. C", 2), ("Dr. D", 1), ("Dr. E", 1), ("Dr. F", 1)]):
        for v in range(veces):
            crear(cirujano=cirujano, fechaCirugia=f"2026-10-{10 + i}T{8 + 2 * v:02d}:00")

    top = _stats(client)["topCirujanos"]

    assert len(top) == 5
    assert top[:2] == [{"nombre": "Dr. A", "total": 3}, {"nombre": "Dr. C", "total": 2}]


def test_cuenta_canceladas_y_las_separa_por_estatus(client, crear):
    crear()
    id_ = crear(quirofano="Quirófano 2").json()["id"]
    client.post(f"/cirugias/{id_}/cancelar", json={"motivo": "Paciente con fiebre"})

    s = _stats(client)

    assert s["total"] == 2
    assert {e["nombre"]: e["total"] for e in s["porEstatus"]} == {"En espera": 1, "Cancelada": 1}


def test_sin_datos(client):
    s = _stats(client, anio=2030)
    assert (s["total"], s["aseguradoraTop"], s["topCirujanos"]) == (0, None, [])


def test_anio_por_defecto_es_el_actual(client):
    from app import config
    assert client.get("/estadisticas").json()["anio"] == config.ahora().year


@pytest.mark.parametrize("quien, codigo", [("admin", 200), ("andrea", 200), ("tv", 403)])
def test_las_ven_todos_menos_el_visualizador(sesion, quien, codigo):
    assert sesion(quien).get("/estadisticas").status_code == codigo


def test_por_especialidad_y_por_equipo(client, crear):
    arco = client.post("/equipos", json={"nombre": "Arco en C"}).json()["id"]
    client.post("/medicos", json={"nombre": "Dr. Roberto Gómez", "especialidad": "Traumatología"})
    crear(equipoIds=[arco])
    crear(cirujano="Dr. Roberto Gómez", quirofano="Quirófano 2", equipoIds=[arco])
    crear(cirujano="Dr. Roberto Gómez", quirofano="Quirófano 3")

    s = _stats(client)

    assert s["porEspecialidad"] == [{"nombre": "Traumatología", "total": 2}, {"nombre": "Cirugía general", "total": 1}]
    assert s["porEquipo"] == [{"nombre": "Arco en C", "total": 2}]
