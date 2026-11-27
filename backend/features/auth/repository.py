"""Acceso a datos del Vertical Slice de Autenticación Multiusuario."""

from datetime import datetime
from typing import Optional

from backend.shared.database import get_connection


def _map_user(row) -> dict:
    """Convierte una fila SQLite de usuario en diccionario normalizado."""
    data = dict(row)
    data["activo"] = bool(data.get("activo", 1))
    return data


def find_user_by_username_or_email(identifier: str) -> Optional[dict]:
    """Busca un usuario por username o email sin distinguir mayúsculas."""
    ident_clean = identifier.strip()
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                id, username, nombre_completo, email, rol,
                activo, password_hash, creado_en
            FROM usuarios
            WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)
            """,
            (ident_clean, ident_clean),
        ).fetchone()
        return _map_user(row) if row else None


def find_user_by_id(user_id: int) -> Optional[dict]:
    """Obtiene el perfil público de un usuario por su ID."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                id, username, nombre_completo, email, rol,
                activo, creado_en
            FROM usuarios
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
        return _map_user(row) if row else None


def username_exists(username: str) -> bool:
    """Indica si ya existe un usuario con el username indicado."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM usuarios WHERE LOWER(username) = LOWER(?)",
            (username.strip(),),
        ).fetchone()
        return row is not None


def email_exists(email: str) -> bool:
    """Indica si ya existe un usuario con el correo indicado."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM usuarios WHERE LOWER(email) = LOWER(?)",
            (email.strip(),),
        ).fetchone()
        return row is not None


def insert_user(
    username: str,
    nombre_completo: str,
    email: str,
    rol: str,
    password_hash: str,
) -> dict:
    """Inserta un nuevo usuario institucional y devuelve su perfil público."""
    now_iso = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO usuarios (
                username, nombre_completo, email, rol, activo,
                password_hash, creado_en
            )
            VALUES (?, ?, ?, ?, 1, ?, ?)
            """,
            (
                username,
                nombre_completo.strip(),
                email,
                rol.strip() or "Docente",
                password_hash,
                now_iso,
            ),
        )
        user_id = cursor.lastrowid
        row = conn.execute(
            """
            SELECT
                id, username, nombre_completo, email, rol,
                activo, creado_en
            FROM usuarios
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
        return _map_user(row)


def list_all_users() -> list[dict]:
    """Lista todos los usuarios junto con sus sesiones activas vigentes."""
    now_iso = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                u.id,
                u.username,
                u.nombre_completo,
                u.email,
                u.rol,
                u.activo,
                u.creado_en,
                COUNT(
                    CASE
                        WHEN s.activo = 1 AND s.expira_en > ? THEN 1
                    END
                ) AS sesiones_activas
            FROM usuarios u
            LEFT JOIN sesiones s ON s.usuario_id = u.id
            GROUP BY u.id
            ORDER BY u.id ASC
            """,
            (now_iso,),
        ).fetchall()
        return [_map_user(r) for r in rows]


def update_user_role_or_status(
    user_id: int,
    rol: Optional[str] = None,
    activo: Optional[bool] = None,
) -> Optional[dict]:
    """Actualiza el rol y/o estado activo de un usuario existente."""
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id, rol, activo FROM usuarios WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not existing:
            return None

        new_rol = rol if rol is not None else existing["rol"]
        new_activo = (
            int(activo) if activo is not None else int(existing["activo"])
        )

        conn.execute(
            "UPDATE usuarios SET rol = ?, activo = ? WHERE id = ?",
            (new_rol, new_activo, user_id),
        )
        row = conn.execute(
            """
            SELECT
                id, username, nombre_completo, email, rol,
                activo, creado_en
            FROM usuarios
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
        return _map_user(row)
