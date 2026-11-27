"""Acceso a datos del Vertical Slice de Informes por Alumno y Total."""

from typing import Optional

from backend.shared.database import get_connection


def fetch_alumno_by_dni(dni: str) -> Optional[dict]:
    """Obtiene los datos de un alumno por su DNI."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM alumnos WHERE dni = ?",
            (dni,),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["nombre_completo"] = (
            f"{data['nombre']} {data['apellido']}".strip()
        )
        return data


def fetch_all_alumnos(curso: Optional[str] = None) -> list[dict]:
    """Obtiene el listado de alumnos filtrable por curso/comisión."""
    with get_connection() as conn:
        if curso and curso.strip():
            rows = conn.execute(
                """
                SELECT * FROM alumnos
                WHERE LOWER(curso) = LOWER(?)
                ORDER BY apellido ASC, nombre ASC
                """,
                (curso.strip(),),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM alumnos ORDER BY apellido ASC, nombre ASC"
            ).fetchall()
        result = []
        for row in rows:
            data = dict(row)
            data["nombre_completo"] = (
                f"{data['nombre']} {data['apellido']}".strip()
            )
            result.append(data)
        return result


def fetch_historial_by_dni(dni: str) -> list[dict]:
    """Obtiene el historial cronológico completo de asistencias de un DNI."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                a.id,
                a.dni,
                (al.nombre || ' ' || al.apellido) AS nombre_completo,
                al.legajo,
                al.curso,
                a.materia,
                a.estado,
                a.fecha,
                a.hora_entrada,
                a.hora_salida,
                a.minutos_retraso,
                a.justificacion_estado,
                a.observaciones,
                a.registrado_por
            FROM asistencias a
            JOIN alumnos al ON al.dni = a.dni
            WHERE a.dni = ?
            ORDER BY a.fecha DESC, a.id DESC
            """,
            (dni,),
        ).fetchall()
        return [dict(r) for r in rows]


def fetch_registros_filtrados(
    curso: Optional[str] = None,
    materia: Optional[str] = None,
    fecha_desde: Optional[str] = None,
    fecha_hasta: Optional[str] = None,
) -> list[dict]:
    """Consulta registros de asistencia con filtros para informe total."""
    clauses: list[str] = []
    params: list = []

    if curso and curso.strip():
        clauses.append("LOWER(al.curso) = LOWER(?)")
        params.append(curso.strip())
    if materia and materia.strip():
        clauses.append("LOWER(a.materia) = LOWER(?)")
        params.append(materia.strip())
    if fecha_desde and fecha_desde.strip():
        clauses.append("a.fecha >= ?")
        params.append(fecha_desde.strip())
    if fecha_hasta and fecha_hasta.strip():
        clauses.append("a.fecha <= ?")
        params.append(fecha_hasta.strip())

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT
            a.id,
            a.dni,
            (al.nombre || ' ' || al.apellido) AS nombre_completo,
            al.legajo,
            al.curso,
            a.materia,
            a.estado,
            a.fecha,
            a.hora_entrada,
            a.hora_salida,
            a.minutos_retraso,
            a.justificacion_estado,
            a.observaciones,
            a.registrado_por
        FROM asistencias a
        JOIN alumnos al ON al.dni = a.dni
        {where_sql}
        ORDER BY a.fecha DESC, a.id DESC
    """
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def fetch_limites_por_materia() -> dict[str, float]:
    """Devuelve el mapa de nombre de materia en minúsculas -> limite_faltas."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT nombre, limite_faltas FROM cursos WHERE activo = 1"
        ).fetchall()
        return {
            row["nombre"].strip().lower(): float(row["limite_faltas"])
            for row in rows
        }


def fetch_dashboard_raw_data() -> dict:
    """Obtiene alumnos y registros base para la Dashboard institucional."""
    alumnos = fetch_all_alumnos()
    registros = fetch_registros_filtrados()
    return {
        "total_alumnos": len(alumnos),
        "alumnos": alumnos,
        "registros": registros,
    }
