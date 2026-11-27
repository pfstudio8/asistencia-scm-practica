"""Lógica de negocio del Vertical Slice de Cursos."""

import sqlite3
from typing import Optional

from fastapi import HTTPException, status

from backend.features.cursos import repository
from backend.features.cursos.schemas import (
    CursoCreateRequest,
    CursoResponse,
    CursoUpdateRequest,
    LimiteFaltasCursoRequest,
)
from backend.shared.database import get_limite_faltas_config


def listar_cursos(q: Optional[str] = None) -> list[CursoResponse]:
    """Devuelve la lista de cursos con búsqueda opcional."""
    return [CursoResponse(**c) for c in repository.list_all_cursos(search=q)]


def obtener_curso(curso_id: int) -> CursoResponse:
    """Obtiene un curso por su ID o lanza 404."""
    curso = repository.get_curso_by_id(curso_id)
    if not curso:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el curso con ID {curso_id}.",
        )
    return CursoResponse(**curso)


def crear_curso(payload: CursoCreateRequest) -> CursoResponse:
    """Crea un curso nuevo validando docente y límite de faltas."""
    if payload.docente_id is not None and not repository.docente_exists(
        payload.docente_id
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"No existe el docente asignado (ID {payload.docente_id})."
            ),
        )

    limite = payload.limite_faltas
    if limite is None:
        limite = get_limite_faltas_config()["limite_faltas_default"]

    try:
        created = repository.insert_curso(
            codigo=payload.codigo,
            nombre=payload.nombre.strip(),
            comision=payload.comision.strip() or "3° Año - Comisión A",
            docente_id=payload.docente_id,
            limite_faltas=limite,
            cupo_maximo=payload.cupo_maximo,
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Ya existe un curso registrado con código {payload.codigo}."
            ),
        ) from exc
    return CursoResponse(**created)


def actualizar_curso(
    curso_id: int,
    payload: CursoUpdateRequest,
) -> CursoResponse:
    """Actualiza los metadatos o límite de faltas de un curso."""
    fields_set = payload.model_fields_set
    if (
        "docente_id" in fields_set
        and payload.docente_id is not None
        and not repository.docente_exists(payload.docente_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"No existe el docente asignado (ID {payload.docente_id})."
            ),
        )

    updated = repository.update_curso(
        curso_id=curso_id,
        nombre=payload.nombre,
        comision=payload.comision,
        docente_id=payload.docente_id,
        limite_faltas=payload.limite_faltas,
        cupo_maximo=payload.cupo_maximo,
        activo=payload.activo,
        update_docente="docente_id" in fields_set,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el curso con ID {curso_id}.",
        )
    return CursoResponse(**updated)


def actualizar_limite_faltas_curso(
    curso_id: int,
    payload: LimiteFaltasCursoRequest,
) -> CursoResponse:
    """Modifica específicamente el límite de faltas de un curso."""
    updated = repository.update_curso(
        curso_id=curso_id,
        limite_faltas=payload.limite_faltas,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el curso con ID {curso_id}.",
        )
    return CursoResponse(**updated)


def eliminar_curso(curso_id: int) -> dict:
    """Elimina un curso existente."""
    deleted = repository.delete_curso(curso_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el curso con ID {curso_id}.",
        )
    return {"mensaje": f"Curso N°{curso_id} eliminado correctamente."}
