"""Acceso a datos del Vertical Slice de Docentes."""

from datetime import datetime
from typing import Optional

from backend.shared.database import get_connection


def _map_docente(row) -> dict:
    """Normaliza una fila SQLite de docentes."""
    data = dict(row)
    data["activo"] = bool(data.get("activo", 1))
    data["nombre_completo"] = f"{data['nombre']} {data['apellido']}".strip()
    return data


def list_all_docentes(search: Optional[str] = None) -> list[dict]:
    """Lista docentes ordenados alfabéticamente con búsqueda opcional."""
    with get_connection() as conn:
        if search and search.strip():
            term = f"%{search.strip()}%"
            rows = conn.execute(
                """
                SELECT * FROM docentes
                WHERE dni LIKE ?
                   OR LOWER(nombre) LIKE LOWER(?)
                   OR LOWER(apellido) LIKE LOWER(?)
                   OR LOWER(legajo) LIKE LOWER(?)
                   OR LOWER(especialidad) LIKE LOWER(?)
                ORDER BY apellido ASC, nombre ASC
                """,
                (term, term, term, term, term),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM docentes ORDER BY apellido ASC, nombre ASC"
            ).fetchall()
        return [_map_docente(r) for r in rows]


def get_docente_by_id(docente_id: int) -> Optional[dict]:
    """Busca un docente por su identificador numérico."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM docentes WHERE id = ?",
            (docente_id,),
        ).fetchone()
        return _map_docente(row) if row else None


def get_docente_by_dni(dni: str) -> Optional[dict]:
    """Busca un docente por su DNI."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM docentes WHERE dni = ?",
            (dni,),
        ).fetchone()
        return _map_docente(row) if row else None


def upsert_docente(
    dni: str,
    nombre: str,
    apellido: str,
    legajo: str,
    email: str,
    especialidad: str,
) -> dict:
    """Inserta o actualiza un docente por su DNI."""
    now_iso = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM docentes WHERE dni = ?",
            (dni,),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE docentes
                SET nombre = ?, apellido = ?, legajo = ?, email = ?,
                    especialidad = ?, activo = 1
                WHERE dni = ?
                """,
                (nombre, apellido, legajo, email, especialidad, dni),
            )
            docente_id = existing["id"]
        else:
            cursor = conn.execute(
                """
                INSERT INTO docentes (
                    dni, nombre, apellido, legajo, email,
                    especialidad, activo, creado_en
                )
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    dni,
                    nombre,
                    apellido,
                    legajo,
                    email,
                    especialidad,
                    now_iso,
                ),
            )
            docente_id = cursor.lastrowid
        row = conn.execute(
            "SELECT * FROM docentes WHERE id = ?",
            (docente_id,),
        ).fetchone()
        return _map_docente(row)


def update_docente(
    docente_id: int,
    nombre: Optional[str] = None,
    apellido: Optional[str] = None,
    legajo: Optional[str] = None,
    email: Optional[str] = None,
    especialidad: Optional[str] = None,
    activo: Optional[bool] = None,
) -> Optional[dict]:
    """Actualiza campos editables de un docente existente."""
    with get_connection() as conn:
        current = conn.execute(
            "SELECT * FROM docentes WHERE id = ?",
            (docente_id,),
        ).fetchone()
        if not current:
            return None

        conn.execute(
            """
            UPDATE docentes
            SET nombre = ?, apellido = ?, legajo = ?,
                email = ?, especialidad = ?, activo = ?
            WHERE id = ?
            """,
            (
                nombre.strip() if nombre is not None else current["nombre"],
                (
                    apellido.strip()
                    if apellido is not None
                    else current["apellido"]
                ),
                legajo.strip() if legajo is not None else current["legajo"],
                email.strip() if email is not None else current["email"],
                (
                    especialidad.strip()
                    if especialidad is not None
                    else current["especialidad"]
                ),
                int(activo) if activo is not None else int(current["activo"]),
                docente_id,
            ),
        )
        row = conn.execute(
            "SELECT * FROM docentes WHERE id = ?",
            (docente_id,),
        ).fetchone()
        return _map_docente(row)


def delete_docente(docente_id: int) -> bool:
    """Elimina un docente por su ID dejando sus cursos sin titular."""
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM docentes WHERE id = ?",
            (docente_id,),
        )
        return cursor.rowcount > 0
