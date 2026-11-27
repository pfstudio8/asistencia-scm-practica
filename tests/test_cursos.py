"""Pruebas unitarias y de API del módulo backend.features.cursos."""

from fastapi.testclient import TestClient


def test_crud_cursos_y_limite_faltas(client: TestClient):
    """Prueba creación, límite de faltas propio, edición y eliminación."""
    docentes = client.get("/api/docentes").json()
    docente_id = docentes[0]["id"]

    res = client.post(
        "/api/cursos",
        json={
            "codigo": "ing-4a",
            "nombre": "Ingeniería de Software II",
            "comision": "4° Año - Comisión A",
            "docente_id": docente_id,
            "limite_faltas": 4.0,
            "cupo_maximo": 30,
        },
    )
    assert res.status_code == 201
    curso = res.json()
    assert curso["codigo"] == "ING-4A"
    assert curso["limite_faltas"] == 4.0
    assert curso["docente_id"] == docente_id
    curso_id = curso["id"]

    # Código duplicado -> 409 Conflict
    dup = client.post(
        "/api/cursos",
        json={"codigo": "ING-4A", "nombre": "Otro Curso"},
    )
    assert dup.status_code == 409

    # Actualizar límite de faltas del curso
    patch_lim = client.patch(
        f"/api/cursos/{curso_id}/limite-faltas",
        json={"limite_faltas": 6.5},
    )
    assert patch_lim.status_code == 200
    assert patch_lim.json()["limite_faltas"] == 6.5

    # Eliminar curso
    del_res = client.delete(f"/api/cursos/{curso_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/cursos/{curso_id}").status_code == 404


def test_curso_con_docente_inexistente_falla_404(client: TestClient):
    """No permite asignar un docente inexistente a un curso."""
    res = client.post(
        "/api/cursos",
        json={
            "codigo": "TEST-99",
            "nombre": "Curso Inválido",
            "docente_id": 99999,
        },
    )
    assert res.status_code == 404
