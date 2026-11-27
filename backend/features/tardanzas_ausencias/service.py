"""Lógica de negocio del Vertical Slice de Tardanzas y Ausencias."""

from datetime import datetime
from typing import Optional

from fastapi import HTTPException, status

from backend.features.tardanzas_ausencias import repository
from backend.features.tardanzas_ausencias.schemas import (
    EstadoFaltasResumen,
    IncidenciaOperacionResponse,
    IncidenciaRecordResponse,
    RegistrarAusenteRequest,
    RegistrarTardanzaRequest,
    RevisarJustificacionRequest,
)
from backend.shared.database import (
    evaluar_estado_faltas_alumno,
    find_asistencia_duplicada,
)


def registrar_tardanza(
    payload: RegistrarTardanzaRequest,
    current_user: Optional[dict] = None,
) -> IncidenciaOperacionResponse:
    """Registra una tardanza y evalúa el impacto sobre el límite de faltas."""
    now = datetime.now()
    fecha = payload.fecha or now.date().isoformat()
    hora_entrada = payload.hora_entrada or now.strftime("%H:%M:%S")
    materia = payload.materia.strip() or "Programación III"

    existente = find_asistencia_duplicada(payload.dni, materia, fecha)
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"El alumno con DNI {payload.dni} ya registra asistencia "
                f"({existente['estado']}) para '{materia}' "
                f"en la fecha {fecha}."
            ),
        )

    registrado_por = (
        current_user["username"]
        if current_user
        else (payload.registrado_por.strip() or "Docente")
    )
    usuario_id = current_user["id"] if current_user else None

    created = repository.insert_tardanza(
        dni=payload.dni,
        materia=materia,
        fecha=fecha,
        hora_entrada=hora_entrada,
        minutos_retraso=payload.minutos_retraso,
        justificacion_estado=payload.justificacion_estado,
        observaciones=payload.observaciones.strip(),
        registrado_por=registrado_por,
        nombre_alumno=payload.nombre_alumno,
        curso=payload.curso,
        usuario_id=usuario_id,
    )
    estado_faltas = evaluar_estado_faltas_alumno(payload.dni)
    mensaje = (
        f"Tardanza (+{payload.minutos_retraso} min) registrada para "
        f"DNI {payload.dni} ({created['nombre_completo']})."
    )
    if estado_faltas["alerta_limite"]:
        mensaje = f"{mensaje} {estado_faltas['alerta_limite']}"

    return IncidenciaOperacionResponse(
        mensaje=mensaje,
        registro=IncidenciaRecordResponse(**created),
        control_faltas=EstadoFaltasResumen(**estado_faltas),
    )


def registrar_ausente(
    payload: RegistrarAusenteRequest,
    current_user: Optional[dict] = None,
) -> IncidenciaOperacionResponse:
    """Registra una inasistencia y evalúa si supera el límite de faltas."""
    fecha = payload.fecha or datetime.now().date().isoformat()
    materia = payload.materia.strip() or "Programación III"

    existente = find_asistencia_duplicada(payload.dni, materia, fecha)
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"El alumno con DNI {payload.dni} ya registra asistencia "
                f"({existente['estado']}) para '{materia}' "
                f"en la fecha {fecha}."
            ),
        )

    registrado_por = (
        current_user["username"]
        if current_user
        else (payload.registrado_por.strip() or "Docente")
    )
    usuario_id = current_user["id"] if current_user else None

    created = repository.insert_ausente(
        dni=payload.dni,
        materia=materia,
        fecha=fecha,
        justificacion_estado=payload.justificacion_estado,
        observaciones=payload.observaciones.strip(),
        registrado_por=registrado_por,
        nombre_alumno=payload.nombre_alumno,
        curso=payload.curso,
        usuario_id=usuario_id,
    )
    estado_faltas = evaluar_estado_faltas_alumno(payload.dni)
    mensaje = (
        f"Ausencia ({payload.justificacion_estado.lower()}) registrada "
        f"para DNI {payload.dni}."
    )
    if estado_faltas["alerta_limite"]:
        mensaje = f"{mensaje} {estado_faltas['alerta_limite']}"

    return IncidenciaOperacionResponse(
        mensaje=mensaje,
        registro=IncidenciaRecordResponse(**created),
        control_faltas=EstadoFaltasResumen(**estado_faltas),
    )


def actualizar_estado_justificacion(
    asistencia_id: int,
    payload: RevisarJustificacionRequest,
) -> IncidenciaOperacionResponse:
    """Actualiza la justificación y recalcula el estado de faltas."""
    updated = repository.update_justificacion(
        asistencia_id=asistencia_id,
        justificacion_estado=payload.justificacion_estado,
        observaciones=payload.observaciones,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el registro de asistencia "
            f"N°{asistencia_id}.",
        )
    estado_faltas = evaluar_estado_faltas_alumno(updated["dni"])
    return IncidenciaOperacionResponse(
        mensaje=(
            f"Justificación actualizada a {payload.justificacion_estado}."
        ),
        registro=IncidenciaRecordResponse(**updated),
        control_faltas=EstadoFaltasResumen(**estado_faltas),
    )
