"""Acceso a datos del Vertical Slice de Alumnos."""

from datetime import datetime
from typing import Optional

from backend.shared.database import get_connection


def _map_alumno(row) -> dict:
    """Convierte una fila SQLite de alumnos en diccionario normalizado."""
    data = dict(row)
    data["activo"] = bool(data.get("activo", 1))
    data["nombre_completo"] = f"{data['nombre']} {data['apellido']}".strip()
    return data


def list_all_alumnos(
    search: Optional[str] = None,
    curso: Optional[str] = None,
) -> list[dict]:
    """Lista alumnos con filtrado opcional por texto y curso."""
    clauses: list[str] = []
    params: list = []

    if search and search.strip():
        term = f"%{search.strip()}%"
        clauses.append(
            "(dni LIKE ? OR LOWER(nombre) LIKE LOWER(?) "
            "OR LOWER(apellido) LIKE LOWER(?) "
            "OR LOWER(legajo) LIKE LOWER(?))"
        )
        params.extend([term, term, term, term])

    if curso and curso.strip():
        clauses.append("LOWER(curso) = LOWER(?)")
        params.append(curso.strip())

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = (
        f"SELECT * FROM alumnos {where_sql} "
        "ORDER BY apellido ASC, nombre ASC"
    )
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        return [_map_alumno(r) for r in rows]


def get_by_dni(dni: str) -> Optional[dict]:
    """Busca un alumno por DNI."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM alumnos WHERE dni = ?",
            (dni,),
        ).fetchone()
        return _map_alumno(row) if row else None


def upsert_alumno(
    dni: str,
    nombre: str,
    apellido: str,
    legajo: str,
    email: str,
    curso: str,
) -> dict:
    """Inserta o actualiza un alumno en el padrón por su DNI."""
    now_iso = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT dni FROM alumnos WHERE dni = ?",
            (dni,),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE alumnos
                SET nombre = ?, apellido = ?, legajo = ?,
                    email = ?, curso = ?, activo = 1
                WHERE dni = ?
                """,
                (nombre, apellido, legajo, email, curso, dni),
            )
        else:
            conn.execute(
                """
                INSERT INTO alumnos (
                    dni, nombre, apellido, legajo, email,
                    curso, activo, creado_en
                )
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (dni, nombre, apellido, legajo, email, curso, now_iso),
            )
        row = conn.execute(
            "SELECT * FROM alumnos WHERE dni = ?",
            (dni,),
        ).fetchone()
        return _map_alumno(row)


def deactivate_alumno(dni: str) -> Optional[dict]:
    """Desactiva un alumno del padrón preservando su historial."""
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE alumnos SET activo = 0 WHERE dni = ?",
            (dni,),
        )
        if cursor.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT * FROM alumnos WHERE dni = ?",
            (dni,),
        ).fetchone()
        return _map_alumno(row)
