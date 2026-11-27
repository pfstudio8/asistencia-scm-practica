"""Punto de entrada principal del Sistema Institucional de Asistencia."""

import os
import sys

from backend.app import app  # noqa: F401
from backend.shared.validators import normalizar_dni

# Estado en memoria preservado para compatibilidad con tests v2.1.0
total_asistencias = 0
historial_registros: list[dict] = []


def registrar_asistencia(datos_alumno: dict) -> bool:
    """Registra una asistencia validando el DNI (compatible con v2.1.0)."""
    global total_asistencias

    if not isinstance(datos_alumno, dict):
        return False

    dni = normalizar_dni(datos_alumno.get("dni"))
    if not dni:
        print(
            "[ERROR] Datos inválidos o faltantes para DNI: "
            f"{datos_alumno.get('dni')}"
        )
        return False

    materia = datos_alumno.get("materia", "Programación III")
    total_asistencias += 1
    registro = {"id": total_asistencias, "dni": dni, "materia": materia}
    historial_registros.append(registro)
    print(
        f"[OK] Asistencia N°{total_asistencias} | "
        f"DNI: {dni} | Materia: {materia}"
    )
    return True


def obtener_reporte_estadistico() -> dict:
    """Devuelve el reporte estadístico en memoria compatible con v2.1.0."""
    return {
        "total_asistencias": total_asistencias,
        "detalle": historial_registros,
    }


if __name__ == "__main__":
    is_ci = (
        os.environ.get("CI") == "true"
        or os.environ.get("GITHUB_ACTIONS") == "true"
    )
    is_check = "--check" in sys.argv

    if is_ci or is_check:
        print("=== VERIFICACIÓN SISTEMA DE ASISTENCIA v4.0.0 ===")
        registrar_asistencia(
            {"dni": "40123456", "materia": "Programación III"}
        )
        print("Reporte:", obtener_reporte_estadistico())
    else:
        import uvicorn

        port = int(os.environ.get("PORT", "8000"))
        print("=" * 62)
        print("  SISTEMA INSTITUCIONAL DE ASISTENCIA v4.0.0 (FastAPI)")
        print(f"  Aplicación Web disponible en: http://127.0.0.1:{port}")
        print(f"  Documentación Swagger: http://127.0.0.1:{port}/docs")
        print("=" * 62)
        uvicorn.run(
            "backend.app:app",
            host="127.0.0.1",
            port=port,
            reload=True,
        )
