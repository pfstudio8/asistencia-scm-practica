"""Endpoints HTTP del Vertical Slice de Cursos."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status

from backend.features.cursos import service
from backend.features.cursos.schemas import (
    CursoCreateRequest,
    CursoResponse,
    CursoUpdateRequest,
    LimiteFaltasCursoRequest,
)
from backend.shared.security import get_optional_current_user

router = APIRouter(prefix="/api/cursos", tags=["Cursos y Materias"])


@router.get("", response_model=list[CursoResponse])
def listar_cursos_endpoint(
    q: Optional[str] = Query(
        default=None,
        description="Filtrar por código, nombre o comisión",
    ),
) -> list[CursoResponse]:
    """Devuelve todos los cursos configurados con su docente y límite."""
    return service.listar_cursos(q=q)


@router.get("/{curso_id}", response_model=CursoResponse)
def obtener_curso_endpoint(curso_id: int) -> CursoResponse:
    """Obtiene el detalle de un curso por ID."""
    return service.obtener_curso(curso_id)


@router.post(
    "",
    response_model=CursoResponse,
    status_code=status.HTTP_201_CREATED,
)
def crear_curso_endpoint(
    payload: CursoCreateRequest,
    _user: Optional[dict] = Depends(get_optional_current_user),
) -> CursoResponse:
    """Da de alta un nuevo curso/asignatura con límite de faltas."""
    return service.crear_curso(payload)


@router.put("/{curso_id}", response_model=CursoResponse)
def actualizar_curso_endpoint(
    curso_id: int,
    payload: CursoUpdateRequest,
    _user: Optional[dict] = Depends(get_optional_current_user),
) -> CursoResponse:
    """Actualiza los datos de un curso existente."""
    return service.actualizar_curso(curso_id, payload)


@router.patch("/{curso_id}/limite-faltas", response_model=CursoResponse)
def actualizar_limite_faltas_endpoint(
    curso_id: int,
    payload: LimiteFaltasCursoRequest,
    _user: Optional[dict] = Depends(get_optional_current_user),
) -> CursoResponse:
    """Establece el límite máximo de faltas permitido para un curso."""
    return service.actualizar_limite_faltas_curso(curso_id, payload)


@router.delete("/{curso_id}")
def eliminar_curso_endpoint(
    curso_id: int,
    _user: Optional[dict] = Depends(get_optional_current_user),
) -> dict:
    """Elimina un curso y sus horarios asociados."""
    return service.eliminar_curso(curso_id)
