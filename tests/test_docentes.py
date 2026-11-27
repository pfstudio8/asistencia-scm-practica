"""Pruebas unitarias y de API del módulo backend.features.docentes."""

from fastapi.testclient import TestClient


def test_crud_completo_docentes(client: TestClient):
    """Verifica alta, listado, actualización y eliminación de docentes."""
    res = client.post(
        "/api/docentes",
        json={
            "dni": "32555666",
            "nombre": "Carolina",
            "apellido": "Ríos",
            "especialidad": "Redes y Seguridad",
            "email": "crios@instituto-scm.edu.ar",
        },
    )
    assert res.status_code == 201
    docente = res.json()
    assert docente["nombre_completo"] == "Carolina Ríos"
    docente_id = docente["id"]

    # Búsqueda por especialidad
    search = client.get("/api/docentes", params={"q": "Redes"})
    assert search.status_code == 200
    assert any(d["id"] == docente_id for d in search.json())

    # Actualización
    upd = client.put(
        f"/api/docentes/{docente_id}",
        json={"especialidad": "Ciberseguridad Aplicada"},
    )
    assert upd.status_code == 200
    assert upd.json()["especialidad"] == "Ciberseguridad Aplicada"

    # Eliminación
    delete_res = client.delete(f"/api/docentes/{docente_id}")
    assert delete_res.status_code == 200
    assert client.get(f"/api/docentes/{docente_id}").status_code == 404


def test_docente_dni_invalido_rechazado(client: TestClient):
    """Rechaza alta de docente con DNI de formato inválido."""
    bad = client.post(
        "/api/docentes",
        json={
            "dni": "123",
            "nombre": "Ana",
            "apellido": "Pérez",
        },
    )
    assert bad.status_code == 422
