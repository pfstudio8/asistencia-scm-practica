"""Pruebas unitarias y de API de backend.features.registrar_asistencia."""

from fastapi.testclient import TestClient


def test_asistencia_con_auditoria_multiusuario(
    client: TestClient,
    preceptor_headers: dict[str, str],
):
    """Al enviar token Bearer, registra automáticamente usuario_id y autor."""
    res = client.post(
        "/api/asistencias/presente",
        json={
            "dni": "49111222",
            "materia": "Programación III",
            "nombre_alumno": "Lucas Navarro",
            "fecha": "2026-11-15",
            "hora_entrada": "18:00:00",
        },
        headers=preceptor_headers,
    )
    assert res.status_code == 201
    reg = res.json()["registro"]
    assert reg["registrado_por"] == "preceptor.scm"
    assert reg["usuario_id"] is not None

    # Filtrar por usuario que registró
    filtered = client.get(
        "/api/asistencias",
        params={"registrado_por": "preceptor.scm", "dni": "49111222"},
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1


def test_salida_sin_entrada_abierta_y_token_invalido(client: TestClient):
    """Rechaza salida sin ingreso previo (404) y token inválido (401)."""
    not_found = client.post(
        "/api/asistencias/salida",
        json={"dni": "49999000", "fecha": "2026-11-15"},
    )
    assert not_found.status_code == 404

    bad_token = client.post(
        "/api/asistencias/presente",
        json={"dni": "49999000", "materia": "Programación III"},
        headers={"Authorization": "Bearer token_falso"},
    )
    assert bad_token.status_code == 401
