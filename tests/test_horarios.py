"""Pruebas unitarias y de API del módulo backend.features.horarios."""

from fastapi.testclient import TestClient


def test_crear_listar_y_detectar_conflictos_horario(client: TestClient):
    """Crea horarios válidos y bloquea choques de aula o docente."""
    cursos = client.get("/api/cursos").json()
    curso_a = cursos[0]
    curso_b = cursos[1]

    # Horario válido en Viernes
    res = client.post(
        "/api/horarios",
        json={
            "curso_id": curso_a["id"],
            "dia_semana": "viernes",
            "hora_inicio": "14:00",
            "hora_fin": "16:00",
            "aula": "Aula 301",
        },
    )
    assert res.status_code == 201
    hor = res.json()
    assert hor["dia_semana"] == "Viernes"
    assert hor["aula"] == "Aula 301"

    # Conflicto en la misma aula y franja superpuesta -> 409
    clash_aula = client.post(
        "/api/horarios",
        json={
            "curso_id": curso_b["id"],
            "dia_semana": "Viernes",
            "hora_inicio": "15:00",
            "hora_fin": "17:00",
            "aula": "aula 301",
        },
    )
    assert clash_aula.status_code == 409

    # Rango horario invertido -> 422
    bad_range = client.post(
        "/api/horarios",
        json={
            "curso_id": curso_b["id"],
            "dia_semana": "Sábado",
            "hora_inicio": "12:00",
            "hora_fin": "10:00",
            "aula": "Aula 302",
        },
    )
    assert bad_range.status_code == 422

    # Filtro por día y eliminación
    listed = client.get("/api/horarios", params={"dia_semana": "Viernes"})
    assert listed.status_code == 200
    assert any(h["id"] == hor["id"] for h in listed.json())

    deleted = client.delete(f"/api/horarios/{hor['id']}")
    assert deleted.status_code == 200
