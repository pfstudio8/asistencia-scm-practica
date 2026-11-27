"""Endpoints HTTP del Vertical Slice de Informes por Alumno y Total."""

from typing import Optional

from fastapi import APIRouter, Query

from backend.features.informe_alumno import service
from backend.features.informe_alumno.schemas import (
    DashboardResumenResponse,
    InformeAlumnoResponse,
    InformeTotalResponse,
)

router = APIRouter(
    prefix="/api/informes",
    tags=["Informes y Métricas de Asistencia"],
)


@router.get("/alumno/{dni}", response_model=InformeAlumnoResponse)
def informe_por_alumno_endpoint(dni: str) -> InformeAlumnoResponse:
    """Genera el informe integral de asistencia e historial de un alumno."""
    return service.generar_informe_por_alumno(dni)


@router.get("/total", response_model=InformeTotalResponse)
def informe_total_endpoint(
    curso: Optional[str] = Query(default=None),
    materia: Optional[str] = Query(default=None),
    condicion: Optional[str] = Query(
        default=None,
        description="REGULAR | EN RIESGO | LIBRE | SIN REGISTROS",
    ),
    fecha_desde: Optional[str] = Query(
        default=None,
        description="Fecha ISO YYYY-MM-DD",
    ),
    fecha_hasta: Optional[str] = Query(
        default=None,
        description="Fecha ISO YYYY-MM-DD",
    ),
) -> InformeTotalResponse:
    """Genera el informe consolidado total y por alumno con filtros."""
    return service.generar_informe_total(
        curso=curso,
        materia=materia,
        condicion=condicion,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
    )


@router.get("/dashboard", response_model=DashboardResumenResponse)
def resumen_dashboard_endpoint() -> DashboardResumenResponse:
    """Obtiene los KPIs consolidados y actividad reciente para Dashboard."""
    return service.obtener_resumen_dashboard()


@router.get("/estadistico")
def reporte_estadistico_endpoint() -> dict:
    """Endpoint compatible con obtener_reporte_estadistico() original."""
    return service.obtener_reporte_estadistico_compatible()
