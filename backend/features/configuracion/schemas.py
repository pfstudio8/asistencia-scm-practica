"""Esquemas Pydantic del Vertical Slice de Configuración de Faltas."""

from pydantic import BaseModel, Field


class LimiteFaltasConfigRequest(BaseModel):
    """Parámetros reglamentarios del límite de faltas institucional."""

    limite_faltas_default: float = Field(..., gt=0, le=100)
    equivalencia_tardanza: float = Field(default=0.5, ge=0.0, le=1.0)
    umbral_alerta_porcentaje: float = Field(default=80.0, ge=50.0, le=100.0)
    aplicar_a_cursos_existentes: bool = Field(default=False)


class LimiteFaltasConfigResponse(BaseModel):
    """Estado actual de la configuración de límite de faltas."""

    limite_faltas_default: float
    equivalencia_tardanza: float
    umbral_alerta_porcentaje: float
    actualizado_en: str
    actualizado_por: str
