"""Acceso a datos del Vertical Slice de Configuración de Faltas."""

from datetime import datetime

from backend.shared.database import (
    get_connection,
    get_limite_faltas_config,
)


def fetch_limite_faltas() -> dict:
    """Obtiene los valores actuales de límite de faltas desde SQLite."""
    return get_limite_faltas_config()


def save_limite_faltas(
    limite_faltas_default: float,
    equivalencia_tardanza: float,
    umbral_alerta_porcentaje: float,
    actualizado_por: str,
    aplicar_a_cursos_existentes: bool = False,
) -> dict:
    """Guarda la configuración de límite de faltas y sincroniza si aplica."""
    now_iso = datetime.now().isoformat(timespec="seconds")
    items = [
        ("limite_faltas_default", str(round(limite_faltas_default, 2))),
        ("equivalencia_tardanza", str(round(equivalencia_tardanza, 2))),
        (
            "umbral_alerta_porcentaje",
            str(round(umbral_alerta_porcentaje, 1)),
        ),
    ]
    with get_connection() as conn:
        for clave, valor in items:
            conn.execute(
                """
                INSERT INTO configuracion
                    (clave, valor, actualizado_en, actualizado_por)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(clave) DO UPDATE SET
                    valor = excluded.valor,
                    actualizado_en = excluded.actualizado_en,
                    actualizado_por = excluded.actualizado_por
                """,
                (clave, valor, now_iso, actualizado_por),
            )
        if aplicar_a_cursos_existentes:
            conn.execute(
                "UPDATE cursos SET limite_faltas = ?",
                (round(limite_faltas_default, 2),),
            )
        return get_limite_faltas_config(conn)
