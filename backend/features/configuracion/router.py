"""Endpoints HTTP del Vertical Slice de Configuración de Faltas."""

from typing import Optional

from fastapi import APIRouter, Depends

from backend.features.configuracion import service
from backend.features.configuracion.schemas import (
    LimiteFaltasConfigRequest,
    LimiteFaltasConfigResponse,
)
from backend.shared.security import get_optional_current_user

router = APIRouter(
    prefix="/api/configuracion",
    tags=["Configuración y Límite de Faltas"],
)


@router.get("/limite-faltas", response_model=LimiteFaltasConfigResponse)
def obtener_limite_faltas_endpoint() -> LimiteFaltasConfigResponse:
    """Consulta el límite reglamentario de faltas vigente."""
    return service.obtener_configuracion_faltas()


@router.put("/limite-faltas", response_model=LimiteFaltasConfigResponse)
def actualizar_limite_faltas_endpoint(
    payload: LimiteFaltasConfigRequest,
    current_user: Optional[dict] = Depends(get_optional_current_user),
) -> LimiteFaltasConfigResponse:
    """Modifica el límite de faltas y reglas de equivalencia institucional."""
    return service.actualizar_configuracion_faltas(
        payload=payload,
        actor=current_user,
    )
