"""Lógica de negocio del Vertical Slice de Alumnos."""

from datetime import datetime
from typing import Optional

from fastapi import HTTPException, status

from backend.features.alumnos import repository
from backend.features.alumnos.schemas import (
    AlumnoCreateRequest,
    AlumnoResponse,
)
from backend.shared.validators import normalizar_dni


def listar_alumnos(
    q: Optional[str] = None,
    curso: Optional[str] = None,
) -> list[AlumnoResponse]:
    """Devuelve el padrón de alumnos aplicando filtros opcionales."""
    items = repository.list_all_alumnos(search=q, curso=curso)
    return [AlumnoResponse(**item) for item in items]


def obtener_alumno_por_dni(dni_raw: str) -> AlumnoResponse:
    """Consulta un alumno por DNI validando su formato."""
    dni = normalizar_dni(dni_raw)
    if not dni:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="El DNI debe contener entre 7 y 10 dígitos numéricos.",
        )
    alumno = repository.get_by_dni(dni)
    if not alumno:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró un alumno registrado con DNI {dni}.",
        )
    return AlumnoResponse(**alumno)


def registrar_o_actualizar_alumno(
    payload: AlumnoCreateRequest,
) -> AlumnoResponse:
    """Da de alta o actualiza los datos de un alumno en el padrón."""
    year = datetime.now().year
    legajo = (
        (payload.legajo or "").strip() or f"LEG-{year}-{payload.dni[-4:]}"
    )
    email = (payload.email or "").strip() or f"alu.{payload.dni}@scm.edu.ar"
    saved = repository.upsert_alumno(
        dni=payload.dni,
        nombre=payload.nombre.strip(),
        apellido=payload.apellido.strip(),
        legajo=legajo,
        email=email,
        curso=payload.curso.strip() or "3° Año - Comisión A",
    )
    return AlumnoResponse(**saved)


def desactivar_alumno(dni_raw: str) -> AlumnoResponse:
    """Da de baja lógica a un alumno del padrón institucional."""
    dni = normalizar_dni(dni_raw)
    if not dni:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="El DNI debe contener entre 7 y 10 dígitos numéricos.",
        )
    updated = repository.deactivate_alumno(dni)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró un alumno registrado con DNI {dni}.",
        )
    return AlumnoResponse(**updated)
