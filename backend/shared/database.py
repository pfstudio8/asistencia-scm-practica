"""Gestión de conexión SQLite, esquema relacional, migraciones y semillas."""

from contextlib import contextmanager
from datetime import datetime, timedelta
import hashlib
import os
from pathlib import Path
import secrets
import sqlite3
from typing import Iterator, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "asistencia.db"

DEFAULT_LIMITE_FALTAS = 5.0
DEFAULT_EQUIVALENCIA_TARDANZA = 0.5
DEFAULT_UMBRAL_ALERTA_PCT = 80.0


def get_db_path() -> Path:
    """Obtiene la ruta SQLite (configurable vía ASISTENCIA_DB_PATH)."""
    env_path = os.environ.get("ASISTENCIA_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Genera un hash seguro PBKDF2-HMAC-SHA256 sin dependencias externas."""
    salt_hex = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_hex.encode("utf-8"),
        120_000,
    ).hex()
    return f"{salt_hex}${derived}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifica una contraseña contra el hash almacenado."""
    if "$" not in stored_hash:
        return False
    salt_hex, _ = stored_hash.split("$", 1)
    expected = hash_password(password, salt=salt_hex)
    return secrets.compare_digest(expected, stored_hash)


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Context manager transaccional SQLite con soporte multiusuario (WAL)."""
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database(seed: bool = True) -> None:
    """Crea tablas, aplica migraciones seguras y carga semillas iniciales."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                nombre_completo TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                rol TEXT NOT NULL DEFAULT 'Docente',
                activo INTEGER NOT NULL DEFAULT 1,
                password_hash TEXT NOT NULL,
                creado_en TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sesiones (
                token TEXT PRIMARY KEY,
                usuario_id INTEGER NOT NULL,
                creado_en TEXT NOT NULL,
                expira_en TEXT NOT NULL,
                activo INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (usuario_id)
                    REFERENCES usuarios(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS configuracion (
                clave TEXT PRIMARY KEY,
                valor TEXT NOT NULL,
                actualizado_en TEXT NOT NULL,
                actualizado_por TEXT NOT NULL DEFAULT 'Sistema'
            );

            CREATE TABLE IF NOT EXISTS alumnos (
                dni TEXT PRIMARY KEY,
                nombre TEXT NOT NULL,
                apellido TEXT NOT NULL,
                legajo TEXT NOT NULL,
                email TEXT DEFAULT '',
                curso TEXT NOT NULL DEFAULT '3° Año - Comisión A',
                activo INTEGER NOT NULL DEFAULT 1,
                creado_en TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS docentes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dni TEXT UNIQUE NOT NULL,
                nombre TEXT NOT NULL,
                apellido TEXT NOT NULL,
                legajo TEXT UNIQUE NOT NULL,
                email TEXT NOT NULL DEFAULT '',
                especialidad TEXT NOT NULL DEFAULT 'Informática',
                activo INTEGER NOT NULL DEFAULT 1,
                creado_en TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS cursos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT UNIQUE NOT NULL,
                nombre TEXT NOT NULL,
                comision TEXT NOT NULL DEFAULT '3° Año - Comisión A',
                docente_id INTEGER,
                limite_faltas REAL NOT NULL DEFAULT 5.0,
                cupo_maximo INTEGER NOT NULL DEFAULT 40,
                activo INTEGER NOT NULL DEFAULT 1,
                creado_en TEXT NOT NULL,
                FOREIGN KEY (docente_id)
                    REFERENCES docentes(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS horarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                curso_id INTEGER NOT NULL,
                docente_id INTEGER,
                dia_semana TEXT NOT NULL,
                hora_inicio TEXT NOT NULL,
                hora_fin TEXT NOT NULL,
                aula TEXT NOT NULL DEFAULT 'Aula 101',
                creado_en TEXT NOT NULL,
                FOREIGN KEY (curso_id)
                    REFERENCES cursos(id) ON DELETE CASCADE,
                FOREIGN KEY (docente_id)
                    REFERENCES docentes(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS asistencias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dni TEXT NOT NULL,
                materia TEXT NOT NULL DEFAULT 'Programación III',
                estado TEXT NOT NULL
                    CHECK(estado IN ('PRESENTE', 'TARDANZA', 'AUSENTE')),
                fecha TEXT NOT NULL,
                hora_entrada TEXT,
                hora_salida TEXT,
                minutos_retraso INTEGER NOT NULL DEFAULT 0,
                justificacion_estado TEXT NOT NULL DEFAULT 'NO_APLICA'
                    CHECK(justificacion_estado IN (
                        'NO_APLICA',
                        'PENDIENTE',
                        'JUSTIFICADA',
                        'INJUSTIFICADA'
                    )),
                observaciones TEXT NOT NULL DEFAULT '',
                registrado_por TEXT NOT NULL DEFAULT 'Sistema',
                usuario_id INTEGER,
                creado_en TEXT NOT NULL,
                FOREIGN KEY (dni) REFERENCES alumnos(dni),
                FOREIGN KEY (usuario_id)
                    REFERENCES usuarios(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_asistencias_dni
                ON asistencias(dni);
            CREATE INDEX IF NOT EXISTS idx_asistencias_fecha
                ON asistencias(fecha);
            CREATE INDEX IF NOT EXISTS idx_asistencias_estado
                ON asistencias(estado);
            CREATE INDEX IF NOT EXISTS idx_sesiones_usuario
                ON sesiones(usuario_id);
            CREATE INDEX IF NOT EXISTS idx_horarios_curso
                ON horarios(curso_id);
            """
        )
        _apply_migrations(conn)

        if seed:
            _seed_if_empty(conn)


def _table_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    """Devuelve los nombres de columnas actuales de una tabla SQLite."""
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {row["name"] for row in rows}


def _apply_migrations(conn: sqlite3.Connection) -> None:
    """Agrega columnas nuevas de manera idempotente a bases existentes."""
    user_cols = _table_columns(conn, "usuarios")
    if "activo" not in user_cols:
        conn.execute(
            "ALTER TABLE usuarios ADD COLUMN activo INTEGER NOT NULL DEFAULT 1"
        )

    asist_cols = _table_columns(conn, "asistencias")
    if "usuario_id" not in asist_cols:
        conn.execute("ALTER TABLE asistencias ADD COLUMN usuario_id INTEGER")


def _seed_config_defaults(conn: sqlite3.Connection, now_iso: str) -> None:
    """Garantiza que existan las claves de configuración institucional."""
    defaults = [
        ("limite_faltas_default", str(DEFAULT_LIMITE_FALTAS)),
        ("equivalencia_tardanza", str(DEFAULT_EQUIVALENCIA_TARDANZA)),
        ("umbral_alerta_porcentaje", str(DEFAULT_UMBRAL_ALERTA_PCT)),
    ]
    conn.executemany(
        """
        INSERT OR IGNORE INTO configuracion
            (clave, valor, actualizado_en, actualizado_por)
        VALUES (?, ?, ?, 'Sistema')
        """,
        [(clave, valor, now_iso) for clave, valor in defaults],
    )


def _seed_if_empty(conn: sqlite3.Connection) -> None:
    """Inserta datos semilla multiusuario y académicos si las tablas están."""
    now_iso = datetime.now().isoformat(timespec="seconds")
    today = datetime.now().date()

    _seed_config_defaults(conn, now_iso)

    user_count = conn.execute(
        "SELECT COUNT(*) AS total FROM usuarios"
    ).fetchone()["total"]
    if user_count == 0:
        usuarios_demo = [
            (
                "admin.scm",
                "Lic. Dirección Académica",
                "admin@instituto-scm.edu.ar",
                "Administrador",
                hash_password("admin123"),
            ),
            (
                "docente.scm",
                "Prof. Facundo Morales",
                "docente@instituto-scm.edu.ar",
                "Coordinador de Cátedra",
                hash_password("admin123"),
            ),
            (
                "preceptor.scm",
                "Clara Méndez",
                "preceptor@instituto-scm.edu.ar",
                "Preceptor/a",
                hash_password("preceptor123"),
            ),
            (
                "docente.bd",
                "Ing. Martín Sosa",
                "msosa@instituto-scm.edu.ar",
                "Docente Titular",
                hash_password("docente123"),
            ),
        ]
        conn.executemany(
            """
            INSERT INTO usuarios (
                username, nombre_completo, email, rol, activo,
                password_hash, creado_en
            )
            VALUES (?, ?, ?, ?, 1, ?, ?)
            """,
            [(*usr, now_iso) for usr in usuarios_demo],
        )

    docente_count = conn.execute(
        "SELECT COUNT(*) AS total FROM docentes"
    ).fetchone()["total"]
    if docente_count == 0:
        docentes_demo = [
            (
                "30111222",
                "Facundo",
                "Morales",
                "DOC-2024-001",
                "docente@instituto-scm.edu.ar",
                "Ingeniería de Software",
            ),
            (
                "29444555",
                "Martín",
                "Sosa",
                "DOC-2024-002",
                "msosa@instituto-scm.edu.ar",
                "Bases de Datos",
            ),
            (
                "31777888",
                "Valeria",
                "Quiroga",
                "DOC-2024-003",
                "vquiroga@instituto-scm.edu.ar",
                "Arquitectura y Sistemas",
            ),
        ]
        conn.executemany(
            """
            INSERT INTO docentes (
                dni, nombre, apellido, legajo, email,
                especialidad, activo, creado_en
            )
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            [(*doc, now_iso) for doc in docentes_demo],
        )

    curso_count = conn.execute(
        "SELECT COUNT(*) AS total FROM cursos"
    ).fetchone()["total"]
    if curso_count == 0:
        doc_rows = conn.execute(
            "SELECT id, dni FROM docentes ORDER BY id ASC"
        ).fetchall()
        doc_map = {row["dni"]: row["id"] for row in doc_rows}
        cursos_demo = [
            (
                "PROG-3A",
                "Programación III",
                "3° Año - Comisión A",
                doc_map.get("30111222"),
                DEFAULT_LIMITE_FALTAS,
                40,
            ),
            (
                "SCM-3A",
                "Gestión de Configuración (SCM)",
                "3° Año - Comisión A",
                doc_map.get("30111222"),
                DEFAULT_LIMITE_FALTAS,
                35,
            ),
            (
                "BD2-3A",
                "Bases de Datos II",
                "3° Año - Comisión A",
                doc_map.get("29444555"),
                DEFAULT_LIMITE_FALTAS,
                40,
            ),
            (
                "ARQ-3B",
                "Arquitectura de Sistemas",
                "3° Año - Comisión B",
                doc_map.get("31777888"),
                DEFAULT_LIMITE_FALTAS,
                35,
            ),
        ]
        conn.executemany(
            """
            INSERT INTO cursos (
                codigo, nombre, comision, docente_id,
                limite_faltas, cupo_maximo, activo, creado_en
            )
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            [(*cur, now_iso) for cur in cursos_demo],
        )

    horario_count = conn.execute(
        "SELECT COUNT(*) AS total FROM horarios"
    ).fetchone()["total"]
    if horario_count == 0:
        cur_rows = conn.execute(
            "SELECT id, codigo, docente_id FROM cursos"
        ).fetchall()
        cur_map = {row["codigo"]: row for row in cur_rows}
        horarios_demo = [
            ("PROG-3A", "Lunes", "18:00", "21:30", "Laboratorio 1"),
            ("SCM-3A", "Martes", "18:00", "21:30", "Aula 204"),
            ("BD2-3A", "Miércoles", "18:00", "21:30", "Laboratorio 2"),
            ("ARQ-3B", "Jueves", "18:00", "21:30", "Aula 105"),
        ]
        to_insert = []
        for codigo, dia, inicio, fin, aula in horarios_demo:
            curso_row = cur_map.get(codigo)
            if curso_row:
                to_insert.append(
                    (
                        curso_row["id"],
                        curso_row["docente_id"],
                        dia,
                        inicio,
                        fin,
                        aula,
                        now_iso,
                    )
                )
        if to_insert:
            conn.executemany(
                """
                INSERT INTO horarios (
                    curso_id, docente_id, dia_semana,
                    hora_inicio, hora_fin, aula, creado_en
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                to_insert,
            )

    student_count = conn.execute(
        "SELECT COUNT(*) AS total FROM alumnos"
    ).fetchone()["total"]
    if student_count == 0:
        alumnos_demo = [
            (
                "40123456",
                "Valentina",
                "Gómez",
                "LEG-2024-014",
                "vgomez@alu.scm.edu.ar",
                "3° Año - Comisión A",
            ),
            (
                "42876543",
                "Mateo",
                "Rodríguez",
                "LEG-2024-028",
                "mrodriguez@alu.scm.edu.ar",
                "3° Año - Comisión A",
            ),
            (
                "41555890",
                "Camila",
                "Fernández",
                "LEG-2024-031",
                "cfernandez@alu.scm.edu.ar",
                "3° Año - Comisión A",
            ),
            (
                "43910234",
                "Santiago",
                "López",
                "LEG-2024-045",
                "slopez@alu.scm.edu.ar",
                "3° Año - Comisión B",
            ),
            (
                "44102938",
                "Lucía",
                "Martínez",
                "LEG-2024-052",
                "lmartinez@alu.scm.edu.ar",
                "3° Año - Comisión B",
            ),
            (
                "39887654",
                "Nicolás",
                "Pereyra",
                "LEG-2024-067",
                "npereyra@alu.scm.edu.ar",
                "3° Año - Comisión B",
            ),
        ]
        conn.executemany(
            """
            INSERT INTO alumnos (
                dni, nombre, apellido, legajo, email,
                curso, activo, creado_en
            )
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            [(*al, now_iso) for al in alumnos_demo],
        )

    attendance_count = conn.execute(
        "SELECT COUNT(*) AS total FROM asistencias"
    ).fetchone()["total"]
    if attendance_count == 0:
        d0 = today.isoformat()
        d1 = (today - timedelta(days=1)).isoformat()
        d2 = (today - timedelta(days=2)).isoformat()
        d3 = (today - timedelta(days=3)).isoformat()

        registros_demo = [
            (
                "40123456",
                "Programación III",
                "PRESENTE",
                d3,
                "18:02:10",
                "21:30:00",
                0,
                "NO_APLICA",
                "Ingreso puntual",
                "docente.scm",
            ),
            (
                "40123456",
                "Gestión de Configuración (SCM)",
                "PRESENTE",
                d2,
                "18:00:45",
                "21:25:12",
                0,
                "NO_APLICA",
                "Asistencia completa",
                "docente.scm",
            ),
            (
                "40123456",
                "Programación III",
                "TARDANZA",
                d1,
                "18:22:00",
                "21:30:00",
                22,
                "PENDIENTE",
                "Demora en transporte público",
                "docente.scm",
            ),
            (
                "40123456",
                "Bases de Datos II",
                "PRESENTE",
                d0,
                "18:04:15",
                None,
                0,
                "NO_APLICA",
                "En aula - cursando",
                "docente.bd",
            ),
            (
                "42876543",
                "Programación III",
                "PRESENTE",
                d2,
                "17:58:30",
                "21:28:00",
                0,
                "NO_APLICA",
                "Ingreso puntual",
                "docente.scm",
            ),
            (
                "42876543",
                "Bases de Datos II",
                "PRESENTE",
                d0,
                "18:01:20",
                None,
                0,
                "NO_APLICA",
                "En laboratorio",
                "docente.bd",
            ),
            (
                "41555890",
                "Programación III",
                "TARDANZA",
                d0,
                "18:19:40",
                None,
                19,
                "PENDIENTE",
                "Presentó constancia laboral a revisar",
                "preceptor.scm",
            ),
            (
                "43910234",
                "Programación III",
                "AUSENTE",
                d1,
                None,
                None,
                0,
                "INJUSTIFICADA",
                "Sin aviso previo",
                "preceptor.scm",
            ),
            (
                "43910234",
                "Bases de Datos II",
                "AUSENTE",
                d0,
                None,
                None,
                0,
                "INJUSTIFICADA",
                "Inasistencia sin certificado",
                "preceptor.scm",
            ),
            (
                "44102938",
                "Gestión de Configuración (SCM)",
                "PRESENTE",
                d1,
                "18:03:11",
                "21:20:00",
                0,
                "NO_APLICA",
                "Práctica aprobada",
                "docente.scm",
            ),
            (
                "39887654",
                "Bases de Datos II",
                "TARDANZA",
                d1,
                "18:27:00",
                "21:15:00",
                27,
                "JUSTIFICADA",
                "Certificado médico validado",
                "docente.bd",
            ),
        ]
        conn.executemany(
            """
            INSERT INTO asistencias (
                dni, materia, estado, fecha, hora_entrada, hora_salida,
                minutos_retraso, justificacion_estado, observaciones,
                registrado_por, creado_en
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [(*reg, now_iso) for reg in registros_demo],
        )


def get_limite_faltas_config(
    conn: Optional[sqlite3.Connection] = None,
) -> dict:
    """Lee la configuración vigente de límite de faltas institucional."""

    def _read(connection: sqlite3.Connection) -> dict:
        rows = connection.execute(
            "SELECT clave, valor, actualizado_en, actualizado_por "
            "FROM configuracion"
        ).fetchall()
        data = {row["clave"]: row["valor"] for row in rows}
        meta = rows[0] if rows else None
        return {
            "limite_faltas_default": float(
                data.get("limite_faltas_default", DEFAULT_LIMITE_FALTAS)
            ),
            "equivalencia_tardanza": float(
                data.get(
                    "equivalencia_tardanza", DEFAULT_EQUIVALENCIA_TARDANZA
                )
            ),
            "umbral_alerta_porcentaje": float(
                data.get(
                    "umbral_alerta_porcentaje", DEFAULT_UMBRAL_ALERTA_PCT
                )
            ),
            "actualizado_en": meta["actualizado_en"] if meta else "",
            "actualizado_por": meta["actualizado_por"] if meta else "Sistema",
        }

    if conn is not None:
        return _read(conn)

    with get_connection() as new_conn:
        return _read(new_conn)


def get_limite_faltas_para_materia(
    materia: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> float:
    """Obtiene el límite de faltas para una materia o el valor global."""

    def _resolve(connection: sqlite3.Connection) -> float:
        if materia and materia.strip():
            row = connection.execute(
                """
                SELECT limite_faltas
                FROM cursos
                WHERE LOWER(nombre) = LOWER(?) AND activo = 1
                LIMIT 1
                """,
                (materia.strip(),),
            ).fetchone()
            if row and row["limite_faltas"] is not None:
                return float(row["limite_faltas"])
        cfg = get_limite_faltas_config(connection)
        return cfg["limite_faltas_default"]

    if conn is not None:
        return _resolve(conn)

    with get_connection() as new_conn:
        return _resolve(new_conn)


def calcular_faltas_de_registros(
    registros: list[dict],
    equivalencia_tardanza: float = DEFAULT_EQUIVALENCIA_TARDANZA,
) -> float:
    """Calcula el total de faltas efectivas acumuladas en una lista."""
    faltas = 0.0
    for reg in registros:
        estado = reg.get("estado")
        justif = reg.get("justificacion_estado", "NO_APLICA")
        if estado == "AUSENTE" and justif != "JUSTIFICADA":
            faltas += 1.0
        elif estado == "TARDANZA" and justif != "JUSTIFICADA":
            faltas += equivalencia_tardanza
    return round(faltas, 2)


def evaluar_estado_faltas_alumno(
    dni: str,
    materia: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> dict:
    """Evalúa faltas acumuladas frente al límite vigente para un alumno."""

    def _eval(connection: sqlite3.Connection) -> dict:
        cfg = get_limite_faltas_config(connection)
        limite = get_limite_faltas_para_materia(materia, connection)
        if materia and materia.strip():
            rows = connection.execute(
                """
                SELECT estado, justificacion_estado
                FROM asistencias
                WHERE dni = ? AND LOWER(materia) = LOWER(?)
                """,
                (dni.strip(), materia.strip()),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT estado, justificacion_estado
                FROM asistencias
                WHERE dni = ?
                """,
                (dni.strip(),),
            ).fetchall()

        registros = [dict(r) for r in rows]
        faltas = calcular_faltas_de_registros(
            registros,
            equivalencia_tardanza=cfg["equivalencia_tardanza"],
        )
        restantes = round(max(0.0, limite - faltas), 2)
        supero_limite = faltas >= limite
        umbral_faltas = limite * (cfg["umbral_alerta_porcentaje"] / 100.0)
        en_alerta = (not supero_limite) and (faltas >= umbral_faltas)

        alerta_mensaje: Optional[str] = None
        if supero_limite:
            alerta_mensaje = (
                f"LÍMITE SUPERADO: el alumno acumula {faltas} faltas "
                f"(máximo permitido: {limite}). Condición: LIBRE."
            )
        elif en_alerta:
            alerta_mensaje = (
                f"ALERTA DE FALTAS: el alumno acumula {faltas} de "
                f"{limite} faltas permitidas (restan {restantes})."
            )

        return {
            "faltas_acumuladas": faltas,
            "limite_faltas": limite,
            "faltas_restantes": restantes,
            "supero_limite_faltas": supero_limite,
            "en_alerta_faltas": en_alerta,
            "alerta_limite": alerta_mensaje,
        }

    if conn is not None:
        return _eval(conn)

    with get_connection() as new_conn:
        return _eval(new_conn)


def ensure_alumno_exists(
    conn: sqlite3.Connection,
    dni: str,
    nombre_completo: Optional[str] = None,
    curso: str = "3° Año - Comisión A",
) -> dict:
    """Garantiza que exista un registro en `alumnos` para el DNI indicado."""
    row = conn.execute(
        "SELECT * FROM alumnos WHERE dni = ?", (dni,)
    ).fetchone()
    if row:
        return dict(row)

    if nombre_completo and nombre_completo.strip():
        partes = nombre_completo.strip().split(" ", 1)
        nombre = partes[0]
        apellido = partes[1] if len(partes) > 1 else "(Registrado por DNI)"
    else:
        nombre = "Alumno"
        apellido = f"DNI {dni}"

    legajo = f"LEG-{datetime.now().year}-{dni[-4:]}"
    now_iso = datetime.now().isoformat(timespec="seconds")

    conn.execute(
        """
        INSERT INTO alumnos (
            dni, nombre, apellido, legajo, email, curso, activo, creado_en
        )
        VALUES (?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (
            dni,
            nombre,
            apellido,
            legajo,
            f"alu.{dni}@scm.edu.ar",
            curso,
            now_iso,
        ),
    )
    created = conn.execute(
        "SELECT * FROM alumnos WHERE dni = ?", (dni,)
    ).fetchone()
    return dict(created)


def find_asistencia_duplicada(
    dni: str,
    materia: str,
    fecha: str,
) -> Optional[dict]:
    """Verifica si ya existe registro para alumno, materia y fecha."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, dni, materia, estado, fecha, hora_entrada, hora_salida
            FROM asistencias
            WHERE dni = ? AND LOWER(materia) = LOWER(?) AND fecha = ?
            LIMIT 1
            """,
            (dni.strip(), materia.strip(), fecha.strip()),
        ).fetchone()
        return dict(row) if row else None
