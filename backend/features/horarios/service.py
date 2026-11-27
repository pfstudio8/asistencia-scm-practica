"""Lógica de negocio del Vertical Slice de Horarios."""

from typing import Optional

from fastapi import HTTPException, status

from backend.features.horarios import repository
from backend.features.horarios.schemas import (
    HorarioCreateRequest,
    HorarioResponse,
)
from backend.shared.validators import validar_dia_semana


def listar_horarios(
    curso_id: Optional[int] = None,
    docente_id: Optional[int] = None,
    dia_semana: Optional[str] = None,
) -> list[HorarioResponse]:
    """Lista horarios aplicando filtros opcionales."""
    dia_norm = None
    if dia_semana and dia_semana.strip():
        try:
            dia_norm = validar_dia_semana(dia_semana)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc

    rows = repository.list_horarios(
        curso_id=curso_id,
        docente_id=docente_id,
        dia_semana=dia_norm,
    )
    return [HorarioResponse(**row) for row in rows]


def crear_horario(payload: HorarioCreateRequest) -> HorarioResponse:
    """Crea un horario verificando curso, docente y conflictos de franja."""
    curso = repository.get_curso_info(payload.curso_id)
    if not curso:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe el curso con ID {payload.curso_id}.",
        )

    docente_id = (
        payload.docente_id
        if payload.docente_id is not None
        else curso.get("docente_id")
    )
    if docente_id is not None and not repository.docente_exists(docente_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe el docente con ID {docente_id}.",
        )

    conflicto = repository.find_conflicto_horario(
        dia_semana=payload.dia_semana,
        hora_inicio=payload.hora_inicio,
        hora_fin=payload.hora_fin,
        aula=payload.aula,
        docente_id=docente_id,
    )
    if conflicto:
        hor = conflicto["horario"]
        if conflicto["tipo"] == "aula":
            detail = (
                f"Conflicto de aula: '{hor['aula']}' ya está ocupada el "
                f"{hor['dia_semana']} de {hor['hora_inicio']} a "
                f"{hor['hora_fin']} por '{hor['curso_nombre']}'."
            )
        else:
            detail = (
                f"Conflicto docente: {hor['docente_nombre']} ya dicta "
                f"'{hor['curso_nombre']}' el {hor['dia_semana']} de "
                f"{hor['hora_inicio']} a {hor['hora_fin']}."
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        )

    created = repository.insert_horario(
        curso_id=payload.curso_id,
        docente_id=docente_id,
        dia_semana=payload.dia_semana,
        hora_inicio=payload.hora_inicio,
        hora_fin=payload.hora_fin,
        aula=payload.aula,
    )
    return HorarioResponse(**created)


def eliminar_horario(horario_id: int) -> dict:
    """Elimina un horario registrado por su ID."""
    deleted = repository.delete_horario(horario_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el horario con ID {horario_id}.",
        )
    return {"mensaje": f"Horario N°{horario_id} eliminado correctamente."}
