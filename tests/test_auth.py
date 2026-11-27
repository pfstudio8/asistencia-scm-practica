"""Pruebas unitarias y de API para autenticación multiusuario y RBAC."""

from fastapi.testclient import TestClient

from backend.shared.security import (
    create_session_token,
    get_user_by_token,
    revoke_session_token,
)


def test_sesiones_simultaneas_multiusuario(client: TestClient):
    """Dos usuarios distintos operan en simultáneo con tokens propios."""
    res_admin = client.post(
        "/api/auth/login",
        json={"username": "admin.scm", "password": "admin123"},
    )
    res_prec = client.post(
        "/api/auth/login",
        json={"username": "preceptor.scm", "password": "preceptor123"},
    )
    assert res_admin.status_code == 200
    assert res_prec.status_code == 200

    tok_admin = res_admin.json()["access_token"]
    tok_prec = res_prec.json()["access_token"]
    assert tok_admin != tok_prec

    me_admin = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {tok_admin}"},
    )
    me_prec = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {tok_prec}"},
    )
    assert me_admin.status_code == 200
    assert me_admin.json()["username"] == "admin.scm"
    assert me_prec.status_code == 200
    assert me_prec.json()["username"] == "preceptor.scm"

    # Cerrar sesión del preceptor no afecta la sesión del admin
    out = client.post(
        "/api/auth/logout",
        headers={"Authorization": f"Bearer {tok_prec}"},
    )
    assert out.status_code == 200

    assert (
        client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {tok_prec}"},
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {tok_admin}"},
        ).status_code
        == 200
    )


def test_rbac_actualizacion_de_roles_y_desactivacion(
    client: TestClient,
    admin_headers: dict[str, str],
    preceptor_headers: dict[str, str],
):
    """Solo roles administrativos pueden modificar roles y desactivar."""
    users = client.get("/api/auth/usuarios", headers=admin_headers).json()
    docente = next(u for u in users if u["username"] == "docente.bd")

    # Preceptor recibe 403 Forbidden
    forbidden = client.patch(
        f"/api/auth/usuarios/{docente['id']}",
        json={"rol": "Administrador"},
        headers=preceptor_headers,
    )
    assert forbidden.status_code == 403

    # Admin cambia rol y desactiva cuenta
    updated = client.patch(
        f"/api/auth/usuarios/{docente['id']}",
        json={"rol": "Auxiliar Docente", "activo": False},
        headers=admin_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["rol"] == "Auxiliar Docente"
    assert updated.json()["activo"] is False

    # Cuenta inactiva no puede iniciar sesión (403)
    blocked = client.post(
        "/api/auth/login",
        json={"username": "docente.bd", "password": "docente123"},
    )
    assert blocked.status_code == 403


def test_registro_duplicado_y_seguridad_token(isolated_db):
    """Valida ciclo de vida de tokens en security.py."""
    token = create_session_token(usuario_id=1)
    user = get_user_by_token(token)
    assert user is not None
    assert user["id"] == 1
    assert revoke_session_token(token) is True
    assert get_user_by_token(token) is None
