"""Lógica de negocio del Vertical Slice de Docentes."""

from datetime import datetime
import sqlite3
from typing import Optional

from fastapi import HTTPException, status

from backend.features.docentes import repository
from backend.features.docentes.schemas import (
    DocenteCreateRequest,
    DocenteResponse,
    DocenteUpdateRequest,
)


def listar_docentes(q: Optional[str] = None) -> list[DocenteResponse]:
    """Devuelve el padrón de docentes con filtrado opcional."""
    items = repository.list_all_docentes(search=q)
    return [DocenteResponse(**item) for item in items]


def obtener_docente(docente_id: int) -> DocenteResponse:
    """Obtiene un docente específico por su ID o lanza 404."""
    docente = repository.get_docente_by_id(docente_id)
    if not docente:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró un docente con ID {docente_id}.",
        )
    return DocenteResponse(**docente)


def crear_o_actualizar_docente(
    payload: DocenteCreateRequest,
) -> DocenteResponse:
    """Da de alta o actualiza los datos de un docente por su DNI."""
    year = datetime.now().year
    legajo = (payload.legajo or "").strip() or f"DOC-{year}-{payload.dni[-4:]}"
    email = (
        (payload.email or "").strip() or f"doc.{payload.dni}@scm.edu.ar"
    )
    especialidad = payload.especialidad.strip() or "Informática"
    try:
        saved = repository.upsert_docente(
            dni=payload.dni,
            nombre=payload.nombre.strip(),
            apellido=payload.apellido.strip(),
            legajo=legajo,
            email=email,
            especialidad=especialidad,
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"El legajo '{legajo}' ya está asignado a otro docente.",
        ) from exc
    return DocenteResponse(**saved)


def actualizar_docente(
    docente_id: int,
    payload: DocenteUpdateRequest,
) -> DocenteResponse:
    """Actualiza datos de un docente existente."""
    try:
        updated = repository.update_docente(
            docente_id=docente_id,
            nombre=payload.nombre,
            apellido=payload.apellido,
            legajo=payload.legajo,
            email=payload.email,
            especialidad=payload.especialidad,
            activo=payload.activo,
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El legajo indicado ya pertenece a otro docente.",
        ) from exc
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró un docente con ID {docente_id}.",
        )
    return DocenteResponse(**updated)


def eliminar_docente(docente_id: int) -> dict:
    """Elimina un docente del padrón."""
    deleted = repository.delete_docente(docente_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró un docente con ID {docente_id}.",
        )
    return {"mensaje": f"Docente N°{docente_id} eliminado correctamente."}
