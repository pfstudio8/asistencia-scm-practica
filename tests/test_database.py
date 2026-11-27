"""Pruebas unitarias del módulo backend.shared.database."""

from pathlib import Path

from backend.shared.database import (
    calcular_faltas_de_registros,
    evaluar_estado_faltas_alumno,
    find_asistencia_duplicada,
    get_connection,
    get_limite_faltas_config,
    get_limite_faltas_para_materia,
    hash_password,
    init_database,
    verify_password,
)


def test_hash_y_verify_password():
    """Genera hashes salteados y verifica contraseñas en tiempo constante."""
    h1 = hash_password("clave123")
    h2 = hash_password("clave123")
    assert h1 != h2
    assert verify_password("clave123", h1) is True
    assert verify_password("otra", h1) is False
    assert verify_password("clave123", "hash_invalido") is False


def test_init_database_crea_tablas_y_semillas(isolated_db: Path):
    """Verifica creación de tablas multiusuario, académicas y semillas."""
    assert isolated_db.exists()
    with get_connection() as conn:
        tablas = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        for esperada in (
            "usuarios",
            "sesiones",
            "configuracion",
            "alumnos",
            "docentes",
            "cursos",
            "horarios",
            "asistencias",
        ):
            assert esperada in tablas

        usuarios = conn.execute(
            "SELECT COUNT(*) AS c FROM usuarios"
        ).fetchone()["c"]
        assert usuarios >= 4


def test_calculo_de_faltas_efectivas():
    """Computa faltas acumuladas según estado y justificación."""
    registros = [
        {"estado": "PRESENTE", "justificacion_estado": "NO_APLICA"},
        {"estado": "AUSENTE", "justificacion_estado": "INJUSTIFICADA"},
        {"estado": "AUSENTE", "justificacion_estado": "JUSTIFICADA"},
        {"estado": "TARDANZA", "justificacion_estado": "PENDIENTE"},
        {"estado": "TARDANZA", "justificacion_estado": "JUSTIFICADA"},
    ]
    assert calcular_faltas_de_registros(registros) == 1.5


def test_configuracion_y_evaluacion_limite_faltas(isolated_db: Path):
    """Obtiene límite configurado y evalúa faltas de un alumno semilla."""
    cfg = get_limite_faltas_config()
    assert cfg["limite_faltas_default"] == 5.0
    assert get_limite_faltas_para_materia("Programación III") == 5.0
    assert get_limite_faltas_para_materia("Materia Inexistente") == 5.0

    estado = evaluar_estado_faltas_alumno("43910234")
    assert estado["faltas_acumuladas"] == 2.0
    assert estado["limite_faltas"] == 5.0
    assert estado["faltas_restantes"] == 3.0
    assert estado["supero_limite_faltas"] is False


def test_find_asistencia_duplicada_y_migracion_idempotente(isolated_db: Path):
    """Reejecutar init_database es idempotente y detecta duplicados."""
    init_database(seed=True)
    with get_connection() as conn:
        row = conn.execute(
            "SELECT dni, materia, fecha FROM asistencias LIMIT 1"
        ).fetchone()
    dup = find_asistencia_duplicada(
        row["dni"],
        row["materia"],
        row["fecha"],
    )
    assert dup is not None
    assert dup["dni"] == row["dni"]
