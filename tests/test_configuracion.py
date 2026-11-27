"""Pruebas unitarias y de API del módulo backend.features.configuracion."""

from fastapi.testclient import TestClient


def test_obtener_y_actualizar_limite_faltas_global(
    client: TestClient,
    admin_headers: dict[str, str],
):
    """Consulta y actualiza el límite institucional sincronizando cursos."""
    initial = client.get("/api/configuracion/limite-faltas")
    assert initial.status_code == 200
    assert initial.json()["limite_faltas_default"] == 5.0

    upd = client.put(
        "/api/configuracion/limite-faltas",
        json={
            "limite_faltas_default": 3.0,
            "equivalencia_tardanza": 0.5,
            "umbral_alerta_porcentaje": 80.0,
            "aplicar_a_cursos_existentes": True,
        },
        headers=admin_headers,
    )
    assert upd.status_code == 200
    body = upd.json()
    assert body["limite_faltas_default"] == 3.0
    assert body["actualizado_por"] == "admin.scm"

    # Verificar que todos los cursos heredaron el nuevo límite
    cursos = client.get("/api/cursos").json()
    assert all(c["limite_faltas"] == 3.0 for c in cursos)
