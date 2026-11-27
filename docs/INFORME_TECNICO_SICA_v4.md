# Informe Técnico de Evolución · SICA v4.0.0

**Proyecto:** Sistema Institucional de Control de Asistencia (`asistencia-scm-practica`)  
**Versión:** `4.0.0` (Evolución desde `v3.0.0`)  
**Fecha:** 26 de noviembre de 2026  
**Stack Tecnológico:** Python 3.10+ · FastAPI · Pydantic v2 · SQLite (WAL) · HTML5/CSS3/ES Modules · Pytest · GitHub Actions  

---

## 1. Resumen Ejecutivo

El software **SICA** fue evolucionado de una aplicación monousuario básica a una plataforma **multiusuario institucional** con gestión académica completa, control reglamentario de límite de faltas, panel consolidado de informes (por alumno y total), cobertura integral de pruebas unitarias por módulo, cumplimiento estricto de **PEP 8** y un **Pipeline de Integración Continua (CI)** en GitHub Actions que ejecuta automáticamente toda la suite de pruebas y validación de estilo en cada `push`.

| Indicador | v3.0.0 (Anterior) | v4.0.0 (Actual) |
| :--- | :---: | :---: |
| Modelo de usuarios | Monousuario (sin tokens) | **Multiusuario con Tokens Bearer + RBAC** |
| Vertical Slices activos | 5 | **9** |
| Entidades académicas gestionables | Solo Alumnos | **Alumnos, Docentes, Cursos y Horarios** |
| Control de límite de faltas | Solo porcentaje | **Límite global y por curso + alertas automáticas** |
| Informes de asistencia | Individual + Dashboard | **Informe Total con filtros + Individual + Exportación CSV** |
| Tests automatizados | 10 tests (2 archivos) | **38 tests unitarios e integración (13 archivos)** |
| Cumplimiento PEP 8 (≤ 79 chars) | Parcial | **100% (0 incidencias en 67 archivos `.py`)** |
| Pipeline CI/CD | Solo `main`/`master` | **Todas las ramas + matriz Python 3.10/3.11 + flake8 + JUnit** |

---

## 2. Arquitectura del Sistema (Vertical Slicing)

```mermaid
flowchart LR
    UI["Frontend SPA<br/>(HTML5 + CSS3 + ES Modules)"] -->|Authorization: Bearer Token| API["FastAPI App (v4.0.0)"]

    subgraph Slices["Vertical Slices (backend/features/)"]
        S1["auth<br/>Multiusuario & RBAC"]
        S2["alumnos<br/>Padrón & Baja Lógica"]
        S3["docentes<br/>CRUD Docentes"]
        S4["cursos<br/>Cursos & Límite Propio"]
        S5["horarios<br/>Grilla & Conflictos"]
        S6["configuracion<br/>Límite Global Faltas"]
        S7["registrar_asistencia<br/>Entrada / Salida DNI"]
        S8["tardanzas_ausencias<br/>Incidencias & Alertas"]
        S9["informe_alumno<br/>Alumno, Total & Dashboard"]
    end

    API --> Slices
    Slices --> SH["Shared Core<br/>(security.py · validators.py · database.py)"]
    SH --> DB[("SQLite WAL<br/>asistencia.db")]
```

---

## 3. Modelo de Datos Relacional (SQLite WAL)

```mermaid
erDiagram
    USUARIOS ||--o{ SESIONES : "mantiene activas"
    USUARIOS ||--o{ ASISTENCIAS : "registra (auditoría)"
    DOCENTES ||--o{ CURSOS : "titular de"
    DOCENTES ||--o{ HORARIOS : "dicta"
    CURSOS ||--o{ HORARIOS : "programado en"
    ALUMNOS ||--o{ ASISTENCIAS : "registra"

    USUARIOS {
        int id PK
        string username UK
        string nombre_completo
        string email UK
        string rol
        int activo
        string password_hash
    }
    SESIONES {
        string token PK
        int usuario_id FK
        string creado_en
        string expira_en
        int activo
    }
    DOCENTES {
        int id PK
        string dni UK
        string nombre
        string apellido
        string legajo UK
        string especialidad
    }
    CURSOS {
        int id PK
        string codigo UK
        string nombre
        string comision
        int docente_id FK
        float limite_faltas
        int cupo_maximo
    }
    HORARIOS {
        int id PK
        int curso_id FK
        int docente_id FK
        string dia_semana
        string hora_inicio
        string hora_fin
        string aula
    }
    ALUMNOS {
        string dni PK
        string nombre
        string apellido
        string legajo
        string curso
        int activo
    }
    ASISTENCIAS {
        int id PK
        string dni FK
        string materia
        string estado
        string fecha
        string justificacion_estado
        string registrado_por
        int usuario_id FK
    }
    CONFIGURACION {
        string clave PK
        string valor
        string actualizado_en
        string actualizado_por
    }
```

---

## 4. Detalle de Cambios Implementados

### 4.1. Soporte Multiusuario y Roles (`auth` + `shared/security.py`)
- Tokens Bearer seguros (`secrets.token_urlsafe(32)`) persistidos en `sesiones` con vencimiento configurable (`12 h`), permitiendo sesiones simultáneas independientes.
- Cuentas semilla preconfiguradas: `admin.scm` (`Administrador`), `docente.scm` (`Coordinador de Cátedra`), `preceptor.scm` (`Preceptor/a`) y `docente.bd` (`Docente Titular`).
- Endpoints: `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET /api/auth/usuarios`, `PATCH /api/auth/usuarios/{user_id}`.
- Control RBAC (`require_roles`) para administración de roles y estado de cuentas, con revocación inmediata de sesiones al desactivar usuarios.
- Concurrencia multiusuario en SQLite mediante `PRAGMA journal_mode = WAL` y `busy_timeout = 5000`, con migraciones seguras para bases ya existentes.

### 4.2. Carga de Alumnos, Docentes, Cursos y Horarios
- **Alumnos (`/api/alumnos`)**: alta/actualización por DNI, búsqueda por texto/curso y baja lógica preservando historial.
- **Docentes (`/api/docentes`)**: gestión completa por DNI, legajo único y especialidad.
- **Cursos (`/api/cursos`)**: alta con código normalizado, comisión, docente asignado, cupo máximo y límite de faltas propio.
- **Horarios (`/api/horarios`)**: asignación de franjas semanales `HH:MM` con validación de rango horario y bloqueo automático de superposiciones (`409 Conflict`) tanto por **aula** como por **docente**.

### 4.3. Límite de Faltas Reglamentario
- Configuración global en `/api/configuracion/limite-faltas` (por defecto `5.0` faltas, equivalencia de tardanza `0.5`, umbral de alerta `80%`) con sincronización opcional a todos los cursos.
- Límite configurable individualmente por curso (`PATCH /api/cursos/{id}/limite-faltas`).
- Evaluación en tiempo real al registrar tardanzas/ausencias devolviendo `control_faltas` (`faltas_acumuladas`, `limite_faltas`, `faltas_restantes`, `supero_limite_faltas`, `en_alerta_faltas`, `alerta_limite`).
- Impacto automático sobre la condición académica: al alcanzar o superar el límite, el alumno pasa a condición **`LIBRE`** independientemente de su porcentaje global.

### 4.4. Panel de Informes por Alumno y Total
- **Informe Total (`GET /api/informes/total`)**: consolidado institucional filtrable por `curso`, `materia`, `condicion`, `fecha_desde` y `fecha_hasta`, con KPIs de regularidad, alertas de límite superado, desglose por curso y materia, tabla comparativa por alumno y exportación a CSV.
- **Informe por Alumno (`GET /api/informes/alumno/{dni}`)**: métricas completas, banner visual del estado respecto al límite de faltas, desglose por asignatura, historial cronológico y descarga CSV individual.

---

## 5. Resultados de Pruebas Unitarias por Módulo

Ejecución validada con `pytest -v`: **38 pruebas aprobadas, 0 fallos (100% éxito)**.

| Módulo de Test | Capacidad Verificada | Tests | Estado |
| :--- | :--- | :---: | :---: |
| `tests/test_validators.py` | Validación de DNI, email, hora `HH:MM`, fecha ISO y días | 7 | PASS |
| `tests/test_database.py` | Hashing PBKDF2, esquema WAL, semillas, faltas y duplicados | 5 | PASS |
| `tests/test_auth.py` | Sesiones simultáneas, logout, RBAC y ciclo de tokens | 3 | PASS |
| `tests/test_alumnos.py` | Alta, actualización, búsqueda y baja lógica de alumnos | 2 | PASS |
| `tests/test_docentes.py` | CRUD de docentes y rechazo de DNI inválido | 2 | PASS |
| `tests/test_cursos.py` | CRUD de cursos, código único, docente FK y límite de faltas | 2 | PASS |
| `tests/test_horarios.py` | Carga de horarios, validación de rangos y choques aula/docente | 1 | PASS |
| `tests/test_configuracion.py` | Límite global de faltas y propagación a cursos | 1 | PASS |
| `tests/test_registrar_asistencia.py` | Auditoría multiusuario por token, salidas y errores 401/404 | 2 | PASS |
| `tests/test_tardanzas_ausencias.py` | Alertas preventivas, superación de límite y recálculo al justificar | 1 | PASS |
| `tests/test_informes.py` | Condición académica con límite, informe total con filtros e individual | 2 | PASS |
| `tests/test_api_slices.py` | Integración E2E de todos los Vertical Slices y Frontend | 4 | PASS |
| `tests/test_main.py` | Compatibilidad hacia atrás con funciones base `v2.1.0` | 6 | PASS |
| **Total** | **Cobertura completa por módulo** | **38** | **100% PASS** |

---

## 6. Auditoría PEP 8 y Buenas Prácticas

- **Archivos Python auditados:** 67 (`main.py`, `backend/**/*.py`, `tests/**/*.py`).
- **Incidencias detectadas:** `0` (longitud máxima estricta de **79 caracteres**, 0 tabulaciones, 0 espacios en blanco finales, 0 imports sin usar, espaciado correcto de 2 líneas en blanco entre definiciones top-level, tipado estático y docstrings en todos los módulos).

---

## 7. Pipeline de Integración Continua (GitHub Actions)

Configurado en `.github/workflows/python-ci.yml`:

```mermaid
flowchart LR
    PUSH["git push (cualquier rama)<br/>o Pull Request"] --> CO["Checkout Código"]
    CO --> PY["Setup Python<br/>Matriz 3.10 y 3.11"]
    PY --> DEP["Instalar Dependencias<br/>(requirements + pytest + flake8)"]
    DEP --> PEP8["Auditoría PEP 8<br/>(flake8 máx. 79 chars)"]
    PEP8 --> TEST["Ejecutar Tests Unitarios<br/>(pytest -v + JUnit XML)"]
    TEST --> CLI["Validar CLI<br/>(python main.py --check)"]
    CLI --> ART["Resumen en Job Summary<br/>+ Artefacto JUnit XML"]
```
