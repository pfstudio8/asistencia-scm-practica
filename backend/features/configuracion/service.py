"""Lógica de negocio del Vertical Slice de Configuración de Faltas."""

from typing import Optional

from backend.features.configuracion import repository
from backend.features.configuracion.schemas import (
    LimiteFaltasConfigRequest,
    LimiteFaltasConfigResponse,
)


def obtener_configuracion_faltas() -> LimiteFaltasConfigResponse:
    """Devuelve la configuración vigente de límite de faltas."""
    return LimiteFaltasConfigResponse(**repository.fetch_limite_faltas())


def actualizar_configuracion_faltas(
    payload: LimiteFaltasConfigRequest,
    actor: Optional[dict] = None,
) -> LimiteFaltasConfigResponse:
    """Actualiza el límite global de faltas registrando quién lo modificó."""
    actualizado_por = actor["username"] if actor else "Sistema"
    updated = repository.save_limite_faltas(
        limite_faltas_default=payload.limite_faltas_default,
        equivalencia_tardanza=payload.equivalencia_tardanza,
        umbral_alerta_porcentaje=payload.umbral_alerta_porcentaje,
        actualizado_por=actualizado_por,
        aplicar_a_cursos_existentes=payload.aplicar_a_cursos_existentes,
    )
    return LimiteFaltasConfigResponse(**updated)
