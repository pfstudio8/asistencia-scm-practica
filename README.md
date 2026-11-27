# SICA · Sistema Institucional de Control de Asistencia (v4.0.0)

Sistema web **multiusuario** de gestión de asistencia académica desarrollado con **Python + FastAPI** bajo arquitectura **Vertical Slicing** y estándares **PEP 8** en el backend, y **HTML5 + CSS3 + JavaScript (ES Modules)** en el frontend.

---

## Funcionalidades Principales (v4.0.0)

1. **Arquitectura Multiusuario y Roles (RBAC)**:
   - Sesiones simultáneas con tokens Bearer persistidos en SQLite (`sesiones`) y concurrencia segura (`PRAGMA journal_mode = WAL`).
   - Roles institucionales (`Administrador`, `Coordinador de Cátedra`, `Docente Titular`, `Preceptor/a`, `Auxiliar Docente`).
   - Auditoría automática de `usuario_id` y `registrado_por` en cada marcación, además de gestión de usuarios/roles desde `/api/auth/usuarios`.
2. **Carga de Alumnos, Docentes, Cursos y Horarios**:
   - Vertical Slices independientes para `alumnos`, `docentes`, `cursos` y `horarios`.
   - Validación de choques horarios por aula y por docente en el mismo día y franja.
3. **Límite de Faltas Reglamentario**:
   - Configuración global editable (`/api/configuracion/limite-faltas`) y límite personalizable por curso (`/api/cursos/{id}/limite-faltas`).
   - Cálculo automático de faltas acumuladas (ausencias injustificadas = `1.0`, tardanzas no justificadas = `0.5`), alertas preventivas y paso automático a condición `LIBRE` al alcanzar o superar el límite.
4. **Panel de Informes por Alumno y Total**:
   - Informe Total Institucional (`/api/informes/total`) con filtros por curso, materia, condición académica y rango de fechas, desglose por curso/materia y tabla comparativa de alumnos.
   - Informe Detallado por Alumno (`/api/informes/alumno/{dni}`) con estado de límite de faltas e historial cronológico.
   - Exportación CSV tanto del informe individual como del informe total.

---

## Cuentas Demo Multiusuario

- **Administrador**: `admin.scm` / `admin123`
- **Coordinador de Cátedra**: `docente.scm` / `admin123`
- **Preceptor/a**: `preceptor.scm` / `preceptor123`
- **Docente Titular**: `docente.bd` / `docente123`

---

## Ejecución y Pruebas

```powershell
# Iniciar servidor web completo (Frontend + API FastAPI en http://127.0.0.1:8000)
.\.venv\Scripts\python.exe main.py

# Ejecutar la suite completa de pruebas unitarias e integración
.\.venv\Scripts\pytest.exe -v
```
