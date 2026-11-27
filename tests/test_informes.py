"""Pruebas unitarias y de API de informes por alumno y total."""

from fastapi.testclient import TestClient

from backend.features.informe_alumno.service import _determinar_condicion


def test_determinar_condicion_con_limite_de_faltas():
    """El límite de faltas prevalece incluso con porcentaje >= 75%."""
    assert (
        _determinar_condicion(
            porcentaje=80.0,
            total=20,
            faltas_acumuladas=5.0,
            limite_faltas=5.0,
        )
        == "LIBRE"
    )
    assert (
        _determinar_condicion(
            porcentaje=80.0,
            total=20,
            faltas_acumuladas=4.0,
            limite_faltas=5.0,
            umbral_alerta_pct=80.0,
        )
        == "EN RIESGO"
    )
    assert (
        _determinar_condicion(
            porcentaje=85.0,
            total=20,
            faltas_acumuladas=2.0,
            limite_faltas=5.0,
        )
        == "REGULAR"
    )
    assert _determinar_condicion(porcentaje=100.0, total=0) == "SIN REGISTROS"


def test_panel_informe_total_y_por_alumno(client: TestClient):
    """Verifica el endpoint consolidado total, filtros e informe puntual."""
    res_total = client.get("/api/informes/total")
    assert res_total.status_code == 200
    data = res_total.json()
    assert data["limite_faltas_vigente"] == 5.0
    assert data["resumen_global"]["total_alumnos"] >= 6
    assert data["resumen_global"]["total_registros"] >= 11
    assert len(data["por_curso"]) >= 2
    assert len(data["por_materia"]) >= 3
    assert len(data["por_alumno"]) == data["resumen_global"]["total_alumnos"]

    # Filtro por curso específico
    res_com_a = client.get(
        "/api/informes/total",
        params={"curso": "3° Año - Comisión A"},
    )
    assert res_com_a.status_code == 200
    alumnos_a = res_com_a.json()["por_alumno"]
    assert len(alumnos_a) >= 1
    assert all(a["curso"] == "3° Año - Comisión A" for a in alumnos_a)

    # Filtro por condición académica
    res_libres = client.get(
        "/api/informes/total",
        params={"condicion": "LIBRE"},
    )
    assert res_libres.status_code == 200
    assert all(
        a["condicion_academica"] == "LIBRE"
        for a in res_libres.json()["por_alumno"]
    )

    # Informe individual incluye métricas de faltas y límite
    res_ind = client.get("/api/informes/alumno/40123456")
    assert res_ind.status_code == 200
    metricas = res_ind.json()["metricas"]
    assert metricas["limite_faltas"] == 5.0
    assert metricas["faltas_acumuladas"] == 0.5
    assert metricas["faltas_restantes"] == 4.5
    assert metricas["supero_limite_faltas"] is False

    # Dashboard y estadístico compatible
    dash = client.get("/api/informes/dashboard")
    assert dash.status_code == 200
    assert "limite_faltas_default" in dash.json()
    est = client.get("/api/informes/estadistico")
    assert est.status_code == 200
    assert "total_asistencias" in est.json()
