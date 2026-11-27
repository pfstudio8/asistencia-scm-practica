"""Lógica de negocio del Vertical Slice de Registro de Asistencia por DNI."""

from datetime import datetime
from typing import Optional

from fastapi import HTTPException, status

from backend.features.registrar_asistencia import repository
from backend.features.registrar_asistencia.schemas import (
    AsistenciaItemResponse,
    MarcarSalidaRequest,
    RegistrarPresenteRequest,
    RegistroOperacionResponse,
)
from backend.shared.database import find_asistencia_duplicada


def registrar_entrada_presente(
    payload: RegistrarPresenteRequest,
    current_user: Optional[dict] = None,
) -> RegistroOperacionResponse:
    """Registra una entrada PRESENTE validando duplicados diarios."""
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

    created = repository.insert_presente(
        dni=payload.dni,
        materia=materia,
        fecha=fecha,
        hora_entrada=hora_entrada,
        observaciones=payload.observaciones.strip(),
        registrado_por=registrado_por,
        nombre_alumno=payload.nombre_alumno,
        curso=payload.curso,
        usuario_id=usuario_id,
    )
    return RegistroOperacionResponse(
        mensaje=(
            f"Entrada registrada exitosamente para DNI {payload.dni} "
            f"({created['nombre_completo']})."
        ),
        registro=AsistenciaItemResponse(**created),
    )


def marcar_salida_por_dni(
    payload: MarcarSalidaRequest,
) -> RegistroOperacionResponse:
    """Registra horario de salida sobre la entrada abierta del alumno."""
    now = datetime.now()
    fecha = payload.fecha or now.date().isoformat()
    hora_salida = payload.hora_salida or now.strftime("%H:%M:%S")

    target = repository.find_open_attendance(
        dni=payload.dni,
        fecha=fecha,
        materia=payload.materia,
        asistencia_id=payload.asistencia_id,
    )
    if not target:
        otra_fecha = repository.find_open_attendance(
            dni=payload.dni,
            fecha=None,
            materia=payload.materia,
            asistencia_id=payload.asistencia_id,
        )
        if otra_fecha:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"No existe entrada abierta para DNI {payload.dni} en "
                    f"la fecha indicada ({fecha}). Existe un ingreso sin "
                    f"salida del día {otra_fecha['fecha']}."
                ),
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"No existe una entrada abierta (sin salida marcada) para "
                f"el DNI {payload.dni}. Registrá primero el ingreso."
            ),
        )

    hora_entrada = target.get("hora_entrada")
    if hora_entrada and hora_salida <= hora_entrada:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"Inconsistencia horaria: la hora de salida ({hora_salida}) "
                f"no puede ser anterior o igual a la hora de entrada "
                f"({hora_entrada})."
            ),
        )

    updated = repository.update_hora_salida_by_id(
        asistencia_id=target["id"],
        hora_salida=hora_salida,
        observaciones=payload.observaciones,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No se pudo actualizar el horario de salida del registro.",
        )

    return RegistroOperacionResponse(
        mensaje=(
            f"Salida marcada a las {hora_salida} para DNI {payload.dni} "
            f"({updated['materia']})."
        ),
        registro=AsistenciaItemResponse(**updated),
    )


def consultar_asistencias(
    dni: Optional[str] = None,
    materia: Optional[str] = None,
    estado: Optional[str] = None,
    fecha: Optional[str] = None,
    registrado_por: Optional[str] = None,
    limit: int = 100,
) -> list[AsistenciaItemResponse]:
    """Devuelve asistencias filtradas según los criterios especificados."""
    items = repository.list_asistencias(
        dni=dni,
        materia=materia,
        estado=estado,
        fecha=fecha,
        registrado_por=registrado_por,
        limit=limit,
    )
    return [AsistenciaItemResponse(**item) for item in items]
