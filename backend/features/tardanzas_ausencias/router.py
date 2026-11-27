"""Endpoints HTTP del Vertical Slice de Tardanzas y Ausencias."""

from typing import Optional

from fastapi import APIRouter, Depends, status

from backend.features.tardanzas_ausencias import service
from backend.features.tardanzas_ausencias.schemas import (
    IncidenciaOperacionResponse,
    RegistrarAusenteRequest,
    RegistrarTardanzaRequest,
    RevisarJustificacionRequest,
)
from backend.shared.security import get_optional_current_user

router = APIRouter(prefix="/api/asistencias", tags=["Tardanzas y Ausencias"])


@router.post(
    "/tardanza",
    response_model=IncidenciaOperacionResponse,
    status_code=status.HTTP_201_CREATED,
)
def registrar_tardanza_endpoint(
    payload: RegistrarTardanzaRequest,
    current_user: Optional[dict] = Depends(get_optional_current_user),
) -> IncidenciaOperacionResponse:
    """Registra una tardanza por DNI con control del límite de faltas."""
    return service.registrar_tardanza(
        payload=payload,
        current_user=current_user,
    )


@router.post(
    "/ausente",
    response_model=IncidenciaOperacionResponse,
    status_code=status.HTTP_201_CREATED,
)
def registrar_ausente_endpoint(
    payload: RegistrarAusenteRequest,
    current_user: Optional[dict] = Depends(get_optional_current_user),
) -> IncidenciaOperacionResponse:
    """Registra una inasistencia por DNI con control del límite de faltas."""
    return service.registrar_ausente(
        payload=payload,
        current_user=current_user,
    )


@router.patch(
    "/{asistencia_id}/justificacion",
    response_model=IncidenciaOperacionResponse,
)
def revisar_justificacion_endpoint(
    asistencia_id: int,
    payload: RevisarJustificacionRequest,
    _current_user: Optional[dict] = Depends(get_optional_current_user),
) -> IncidenciaOperacionResponse:
    """Actualiza el estado de revisión de una justificación."""
    return service.actualizar_estado_justificacion(asistencia_id, payload)
