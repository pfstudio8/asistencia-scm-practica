"""Pruebas unitarias y de API de backend.features.tardanzas_ausencias."""

from fastapi.testclient import TestClient


def test_alerta_y_superacion_de_limite_de_faltas(
    client: TestClient,
    admin_headers: dict[str, str],
):
    """Emite alerta al acercarse y superar el límite de faltas configurado."""
    # Fijar límite institucional en 2.0 faltas para probar el umbral rápido
    client.put(
        "/api/configuracion/limite-faltas",
        json={
            "limite_faltas_default": 2.0,
            "equivalencia_tardanza": 0.5,
            "umbral_alerta_porcentaje": 75.0,
            "aplicar_a_cursos_existentes": True,
        },
        headers=admin_headers,
    )

    dni = "47888999"

    # Falta 1: 1.0 de 2.0 (sin alerta aún)
    r1 = client.post(
        "/api/asistencias/ausente",
        json={
            "dni": dni,
            "materia": "Programación III",
            "fecha": "2026-11-01",
            "justificacion_estado": "INJUSTIFICADA",
            "nombre_alumno": "Bruno Castro",
        },
        headers=admin_headers,
    )
    assert r1.status_code == 201
    ctrl1 = r1.json()["control_faltas"]
    assert ctrl1["faltas_acumuladas"] == 1.0
    assert ctrl1["supero_limite_faltas"] is False

    # Tardanza pendiente: suma 0.5 -> 1.5 de 2.0 (75% -> alerta)
    r2 = client.post(
        "/api/asistencias/tardanza",
        json={
            "dni": dni,
            "materia": "Programación III",
            "fecha": "2026-11-02",
            "minutos_retraso": 20,
            "justificacion_estado": "PENDIENTE",
        },
        headers=admin_headers,
    )
    assert r2.status_code == 201
    ctrl2 = r2.json()["control_faltas"]
    assert ctrl2["faltas_acumuladas"] == 1.5
    assert ctrl2["en_alerta_faltas"] is True
    assert ctrl2["alerta_limite"] is not None

    # Falta 2: suma 1.0 -> 2.5 >= 2.0 (límite superado -> LIBRE)
    r3 = client.post(
        "/api/asistencias/ausente",
        json={
            "dni": dni,
            "materia": "Bases de Datos II",
            "fecha": "2026-11-03",
            "justificacion_estado": "INJUSTIFICADA",
        },
        headers=admin_headers,
    )
    assert r3.status_code == 201
    ctrl3 = r3.json()["control_faltas"]
    assert ctrl3["faltas_acumuladas"] == 2.5
    assert ctrl3["supero_limite_faltas"] is True
    assert "LÍMITE SUPERADO" in r3.json()["mensaje"]

    # Justificar la ausencia N°3 reduce faltas a 1.5 (sale de límite)
    aus_id = r3.json()["registro"]["id"]
    just_res = client.patch(
        f"/api/asistencias/{aus_id}/justificacion",
        json={"justificacion_estado": "JUSTIFICADA"},
    )
    assert just_res.status_code == 200
    assert just_res.json()["control_faltas"]["supero_limite_faltas"] is False
