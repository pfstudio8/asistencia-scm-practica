"""Endpoints HTTP del Vertical Slice de Horarios."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status

from backend.features.horarios import service
from backend.features.horarios.schemas import (
    HorarioCreateRequest,
    HorarioResponse,
)
from backend.shared.security import get_optional_current_user

router = APIRouter(prefix="/api/horarios", tags=["Horarios de Cursada"])


@router.get("", response_model=list[HorarioResponse])
def listar_horarios_endpoint(
    curso_id: Optional[int] = Query(default=None),
    docente_id: Optional[int] = Query(default=None),
    dia_semana: Optional[str] = Query(default=None),
) -> list[HorarioResponse]:
    """Devuelve los horarios cargados filtrables por curso, docente o día."""
    return service.listar_horarios(
        curso_id=curso_id,
        docente_id=docente_id,
        dia_semana=dia_semana,
    )


@router.post(
    "",
    response_model=HorarioResponse,
    status_code=status.HTTP_201_CREATED,
)
def crear_horario_endpoint(
    payload: HorarioCreateRequest,
    _user: Optional[dict] = Depends(get_optional_current_user),
) -> HorarioResponse:
    """Registra una nueva franja horaria evitando solapamientos."""
    return service.crear_horario(payload)


@router.delete("/{horario_id}")
def eliminar_horario_endpoint(
    horario_id: int,
    _user: Optional[dict] = Depends(get_optional_current_user),
) -> dict:
    """Elimina un bloque horario por su identificador."""
    return service.eliminar_horario(horario_id)
