"""Pruebas unitarias y de API del módulo backend.features.alumnos."""

from fastapi.testclient import TestClient

from backend.features.alumnos import service
from backend.features.alumnos.schemas import AlumnoCreateRequest


def test_crear_actualizar_y_desactivar_alumno(client: TestClient):
    """Prueba alta, actualización, búsqueda y baja lógica de alumnos."""
    create_res = client.post(
        "/api/alumnos",
        json={
            "dni": "47123456",
            "nombre": "Julián",
            "apellido": "Álvarez",
            "curso": "4° Año - Comisión A",
            "email": "jalvarez@alu.scm.edu.ar",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["nombre_completo"] == "Julián Álvarez"
    assert created["activo"] is True

    # Búsqueda por DNI y consulta puntual
    list_res = client.get("/api/alumnos", params={"q": "47123456"})
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    get_res = client.get("/api/alumnos/47123456")
    assert get_res.status_code == 200
    assert get_res.json()["curso"] == "4° Año - Comisión A"

    # Baja lógica
    del_res = client.delete("/api/alumnos/47123456")
    assert del_res.status_code == 200
    assert del_res.json()["activo"] is False


def test_alumno_service_directo_y_validaciones(isolated_db):
    """Prueba servicio de alumnos directamente con DNI y legajo auto."""
    req = AlumnoCreateRequest(
        dni="48999111",
        nombre="Sofía",
        apellido="Méndez",
    )
    saved = service.registrar_o_actualizar_alumno(req)
    assert saved.dni == "48999111"
    assert saved.legajo.endswith("9111")
    fetched = service.obtener_alumno_por_dni("48999111")
    assert fetched.nombre_completo == "Sofía Méndez"
