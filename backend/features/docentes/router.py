"""Endpoints HTTP del Vertical Slice de Docentes."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status

from backend.features.docentes import service
from backend.features.docentes.schemas import (
    DocenteCreateRequest,
    DocenteResponse,
    DocenteUpdateRequest,
)
from backend.shared.security import get_optional_current_user

router = APIRouter(prefix="/api/docentes", tags=["Padrón de Docentes"])


@router.get("", response_model=list[DocenteResponse])
def listar_docentes_endpoint(
    q: Optional[str] = Query(
        default=None,
        description="Filtrar por DNI, nombre, apellido, legajo o especialidad",
    ),
) -> list[DocenteResponse]:
    """Lista los docentes registrados con búsqueda opcional."""
    return service.listar_docentes(q=q)


@router.get("/{docente_id}", response_model=DocenteResponse)
def obtener_docente_endpoint(docente_id: int) -> DocenteResponse:
    """Obtiene los datos de un docente por su ID."""
    return service.obtener_docente(docente_id)


@router.post(
    "",
    response_model=DocenteResponse,
    status_code=status.HTTP_201_CREATED,
)
def crear_docente_endpoint(
    payload: DocenteCreateRequest,
    _user: Optional[dict] = Depends(get_optional_current_user),
) -> DocenteResponse:
    """Registra o actualiza un docente en el padrón institucional."""
    return service.crear_o_actualizar_docente(payload)


@router.put("/{docente_id}", response_model=DocenteResponse)
def actualizar_docente_endpoint(
    docente_id: int,
    payload: DocenteUpdateRequest,
    _user: Optional[dict] = Depends(get_optional_current_user),
) -> DocenteResponse:
    """Modifica los datos de un docente existente."""
    return service.actualizar_docente(docente_id, payload)


@router.delete("/{docente_id}")
def eliminar_docente_endpoint(
    docente_id: int,
    _user: Optional[dict] = Depends(get_optional_current_user),
) -> dict:
    """Elimina un docente registrado."""
    return service.eliminar_docente(docente_id)
