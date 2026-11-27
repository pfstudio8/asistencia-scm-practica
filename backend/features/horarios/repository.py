"""Acceso a datos del Vertical Slice de Horarios."""

from datetime import datetime
from typing import Optional

from backend.shared.database import get_connection

SELECT_HORARIO_SQL = """
SELECT
    h.id,
    h.curso_id,
    c.codigo AS curso_codigo,
    c.nombre AS curso_nombre,
    c.comision,
    h.docente_id,
    CASE
        WHEN d.id IS NOT NULL THEN (d.nombre || ' ' || d.apellido)
        ELSE NULL
    END AS docente_nombre,
    h.dia_semana,
    h.hora_inicio,
    h.hora_fin,
    h.aula,
    h.creado_en
FROM horarios h
JOIN cursos c ON c.id = h.curso_id
LEFT JOIN docentes d ON d.id = h.docente_id
"""

ORDER_DIA_SQL = """
ORDER BY
    CASE h.dia_semana
        WHEN 'Lunes' THEN 1
        WHEN 'Martes' THEN 2
        WHEN 'Miércoles' THEN 3
        WHEN 'Jueves' THEN 4
        WHEN 'Viernes' THEN 5
        WHEN 'Sábado' THEN 6
        ELSE 7
    END ASC,
    h.hora_inicio ASC
"""


def list_horarios(
    curso_id: Optional[int] = None,
    docente_id: Optional[int] = None,
    dia_semana: Optional[str] = None,
) -> list[dict]:
    """Lista horarios filtrables por curso, docente o día."""
    clauses: list[str] = []
    params: list = []

    if curso_id is not None:
        clauses.append("h.curso_id = ?")
        params.append(curso_id)
    if docente_id is not None:
        clauses.append("h.docente_id = ?")
        params.append(docente_id)
    if dia_semana and dia_semana.strip():
        clauses.append("LOWER(h.dia_semana) = LOWER(?)")
        params.append(dia_semana.strip())

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"{SELECT_HORARIO_SQL} {where_sql} {ORDER_DIA_SQL}"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def get_curso_info(curso_id: int) -> Optional[dict]:
    """Obtiene datos básicos del curso para validar relación y docente."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, nombre, docente_id FROM cursos WHERE id = ?",
            (curso_id,),
        ).fetchone()
        return dict(row) if row else None


def docente_exists(docente_id: int) -> bool:
    """Verifica existencia de un docente."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM docentes WHERE id = ?",
            (docente_id,),
        ).fetchone()
        return row is not None


def find_conflicto_horario(
    dia_semana: str,
    hora_inicio: str,
    hora_fin: str,
    aula: str,
    docente_id: Optional[int],
) -> Optional[dict]:
    """Detecta solapamiento horario en la misma aula o con el mismo docente."""
    with get_connection() as conn:
        aula_conflict = conn.execute(
            f"""
            {SELECT_HORARIO_SQL}
            WHERE h.dia_semana = ?
              AND LOWER(h.aula) = LOWER(?)
              AND h.hora_inicio < ?
              AND h.hora_fin > ?
            LIMIT 1
            """,
            (dia_semana, aula.strip(), hora_fin, hora_inicio),
        ).fetchone()
        if aula_conflict:
            return {"tipo": "aula", "horario": dict(aula_conflict)}

        if docente_id is not None:
            doc_conflict = conn.execute(
                f"""
                {SELECT_HORARIO_SQL}
                WHERE h.dia_semana = ?
                  AND h.docente_id = ?
                  AND h.hora_inicio < ?
                  AND h.hora_fin > ?
                LIMIT 1
                """,
                (dia_semana, docente_id, hora_fin, hora_inicio),
            ).fetchone()
            if doc_conflict:
                return {"tipo": "docente", "horario": dict(doc_conflict)}

        return None


def insert_horario(
    curso_id: int,
    docente_id: Optional[int],
    dia_semana: str,
    hora_inicio: str,
    hora_fin: str,
    aula: str,
) -> dict:
    """Persiste un nuevo bloque horario."""
    now_iso = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO horarios (
                curso_id, docente_id, dia_semana,
                hora_inicio, hora_fin, aula, creado_en
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                curso_id,
                docente_id,
                dia_semana,
                hora_inicio,
                hora_fin,
                aula.strip(),
                now_iso,
            ),
        )
        row = conn.execute(
            f"{SELECT_HORARIO_SQL} WHERE h.id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return dict(row)


def delete_horario(horario_id: int) -> bool:
    """Elimina un bloque horario por su ID."""
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM horarios WHERE id = ?",
            (horario_id,),
        )
        return cursor.rowcount > 0
