"""Gestión de sesiones multiusuario, tokens Bearer y control de roles."""

from datetime import datetime, timedelta
import secrets
from typing import Callable, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.shared.database import get_connection

ROLES_VALIDOS: tuple[str, ...] = (
    "Administrador",
    "Coordinador de Cátedra",
    "Docente Titular",
    "Preceptor/a",
    "Auxiliar Docente",
    "Docente",
)

ROLES_ADMINISTRACION: tuple[str, ...] = (
    "Administrador",
    "Coordinador de Cátedra",
)

SESSION_DURATION_HOURS = 12

bearer_scheme = HTTPBearer(auto_error=False)


def create_session_token(
    usuario_id: int,
    duration_hours: int = SESSION_DURATION_HOURS,
) -> str:
    """Crea y persiste un token de sesión único para el usuario."""
    now = datetime.now()
    expires = now + timedelta(hours=duration_hours)
    token = secrets.token_urlsafe(32)
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO sesiones (
                token, usuario_id, creado_en, expira_en, activo
            )
            VALUES (?, ?, ?, ?, 1)
            """,
            (
                token,
                usuario_id,
                now.isoformat(timespec="seconds"),
                expires.isoformat(timespec="seconds"),
            ),
        )
    return token


def revoke_session_token(token: str) -> bool:
    """Revoca una sesión activa mediante su token."""
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE sesiones SET activo = 0 WHERE token = ? AND activo = 1",
            (token,),
        )
        return cursor.rowcount > 0


def revoke_all_user_sessions(usuario_id: int) -> int:
    """Revoca todas las sesiones activas de un usuario específico."""
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE sesiones SET activo = 0 "
            "WHERE usuario_id = ? AND activo = 1",
            (usuario_id,),
        )
        return cursor.rowcount


def get_user_by_token(token: str) -> Optional[dict]:
    """Obtiene el usuario asociado a un token activo y vigente."""
    if not token or not token.strip():
        return None
    now_iso = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                u.id,
                u.username,
                u.nombre_completo,
                u.email,
                u.rol,
                u.activo,
                u.creado_en,
                s.token,
                s.expira_en
            FROM sesiones s
            JOIN usuarios u ON u.id = s.usuario_id
            WHERE s.token = ?
              AND s.activo = 1
              AND u.activo = 1
              AND s.expira_en > ?
            LIMIT 1
            """,
            (token.strip(), now_iso),
        ).fetchone()
        if not row:
            return None
        user = dict(row)
        user["activo"] = bool(user["activo"])
        return user


def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(
        bearer_scheme
    ),
) -> Optional[dict]:
    """Devuelve el usuario autenticado si se envió Authorization Bearer."""
    if credentials is None:
        return None
    user = get_user_by_token(credentials.credentials)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión inválida o expirada. Iniciá sesión nuevamente.",
        )
    return user


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(
        bearer_scheme
    ),
) -> dict:
    """Exige un token Bearer válido y devuelve el perfil del usuario activo."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticación requerida. Enviá un token Bearer válido.",
        )
    user = get_user_by_token(credentials.credentials)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión inválida o expirada. Iniciá sesión nuevamente.",
        )
    return user


def require_roles(*allowed_roles: str) -> Callable:
    """Genera una dependencia FastAPI que valida permisos por rol (RBAC)."""

    def _role_checker(
        current_user: dict = Depends(get_current_user),
    ) -> dict:
        if current_user["rol"] not in allowed_roles:
            roles_txt = ", ".join(allowed_roles)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Permiso denegado para el rol '{current_user['rol']}'. "
                    f"Se requiere uno de: {roles_txt}."
                ),
            )
        return current_user

    return _role_checker
