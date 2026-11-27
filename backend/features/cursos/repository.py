"""Acceso a datos del Vertical Slice de Cursos."""

from datetime import datetime
from typing import Optional

from backend.shared.database import get_connection

SELECT_CURSO_SQL = """
SELECT
    c.id,
    c.codigo,
    c.nombre,
    c.comision,
    c.docente_id,
    CASE
        WHEN d.id IS NOT NULL THEN (d.nombre || ' ' || d.apellido)
        ELSE NULL
    END AS docente_nombre,
    c.limite_faltas,
    c.cupo_maximo,
    (
        SELECT COUNT(*) FROM horarios h WHERE h.curso_id = c.id
    ) AS total_horarios,
    c.activo,
    c.creado_en
FROM cursos c
LEFT JOIN docentes d ON d.id = c.docente_id
"""


def _map_curso(row) -> dict:
    """Normaliza una fila SQLite de cursos."""
    data = dict(row)
    data["activo"] = bool(data.get("activo", 1))
    data["limite_faltas"] = float(data["limite_faltas"])
    return data


def list_all_cursos(search: Optional[str] = None) -> list[dict]:
    """Lista los cursos ordenados por nombre con búsqueda opcional."""
    with get_connection() as conn:
        if search and search.strip():
            term = f"%{search.strip()}%"
            rows = conn.execute(
                f"""
                {SELECT_CURSO_SQL}
                WHERE LOWER(c.codigo) LIKE LOWER(?)
                   OR LOWER(c.nombre) LIKE LOWER(?)
                   OR LOWER(c.comision) LIKE LOWER(?)
                ORDER BY c.nombre ASC, c.comision ASC
                """,
                (term, term, term),
            ).fetchall()
        else:
            rows = conn.execute(
                f"{SELECT_CURSO_SQL} ORDER BY c.nombre ASC, c.comision ASC"
            ).fetchall()
        return [_map_curso(r) for r in rows]


def get_curso_by_id(curso_id: int) -> Optional[dict]:
    """Obtiene un curso por su ID."""
    with get_connection() as conn:
        row = conn.execute(
            f"{SELECT_CURSO_SQL} WHERE c.id = ?",
            (curso_id,),
        ).fetchone()
        return _map_curso(row) if row else None


def docente_exists(docente_id: int) -> bool:
    """Verifica si existe un docente con el ID indicado."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM docentes WHERE id = ?",
            (docente_id,),
        ).fetchone()
        return row is not None


def insert_curso(
    codigo: str,
    nombre: str,
    comision: str,
    docente_id: Optional[int],
    limite_faltas: float,
    cupo_maximo: int,
) -> dict:
    """Inserta un nuevo curso y devuelve su representación completa."""
    now_iso = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO cursos (
                codigo, nombre, comision, docente_id,
                limite_faltas, cupo_maximo, activo, creado_en
            )
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                codigo,
                nombre,
                comision,
                docente_id,
                limite_faltas,
                cupo_maximo,
                now_iso,
            ),
        )
        row = conn.execute(
            f"{SELECT_CURSO_SQL} WHERE c.id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return _map_curso(row)


def update_curso(
    curso_id: int,
    nombre: Optional[str] = None,
    comision: Optional[str] = None,
    docente_id: Optional[int] = None,
    limite_faltas: Optional[float] = None,
    cupo_maximo: Optional[int] = None,
    activo: Optional[bool] = None,
    update_docente: bool = False,
) -> Optional[dict]:
    """Actualiza campos editables de un curso existente."""
    with get_connection() as conn:
        current = conn.execute(
            "SELECT * FROM cursos WHERE id = ?",
            (curso_id,),
        ).fetchone()
        if not current:
            return None

        final_docente_id = (
            docente_id if update_docente else current["docente_id"]
        )
        conn.execute(
            """
            UPDATE cursos
            SET nombre = ?, comision = ?, docente_id = ?,
                limite_faltas = ?, cupo_maximo = ?, activo = ?
            WHERE id = ?
            """,
            (
                nombre.strip() if nombre is not None else current["nombre"],
                (
                    comision.strip()
                    if comision is not None
                    else current["comision"]
                ),
                final_docente_id,
                (
                    float(limite_faltas)
                    if limite_faltas is not None
                    else float(current["limite_faltas"])
                ),
                (
                    cupo_maximo
                    if cupo_maximo is not None
                    else int(current["cupo_maximo"])
                ),
                int(activo) if activo is not None else int(current["activo"]),
                curso_id,
            ),
        )
        row = conn.execute(
            f"{SELECT_CURSO_SQL} WHERE c.id = ?",
            (curso_id,),
        ).fetchone()
        return _map_curso(row)


def delete_curso(curso_id: int) -> bool:
    """Elimina un curso y en cascada sus horarios asociados."""
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM cursos WHERE id = ?",
            (curso_id,),
        )
        return cursor.rowcount > 0
