"""Esquemas Pydantic del Vertical Slice de Horarios."""

from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from backend.shared.validators import validar_dia_semana, validar_hora_hhmm


class HorarioCreateRequest(BaseModel):
    """Datos de entrada para asignar una franja horaria a un curso."""

    curso_id: int = Field(..., ge=1)
    docente_id: Optional[int] = Field(default=None, ge=1)
    dia_semana: str = Field(..., min_length=5, max_length=15)
    hora_inicio: str = Field(..., description="Hora de inicio HH:MM")
    hora_fin: str = Field(..., description="Hora de fin HH:MM")
    aula: str = Field(default="Aula 101", min_length=2, max_length=60)

    @field_validator("dia_semana")
    @classmethod
    def check_dia(cls, value: str) -> str:
        """Normaliza y valida el día de la semana."""
        return validar_dia_semana(value)

    @field_validator("hora_inicio", "hora_fin")
    @classmethod
    def check_hora(cls, value: str) -> str:
        """Valida formato horario HH:MM."""
        return validar_hora_hhmm(value)

    @model_validator(mode="after")
    def check_rango_horario(self) -> "HorarioCreateRequest":
        """Verifica que la hora de fin sea posterior a la de inicio."""
        if self.hora_fin <= self.hora_inicio:
            raise ValueError(
                "La hora de finalización debe ser posterior a la de inicio."
            )
        return self


class HorarioResponse(BaseModel):
    """Representación de un bloque horario con curso y docente."""

    id: int
    curso_id: int
    curso_codigo: str
    curso_nombre: str
    comision: str
    docente_id: Optional[int] = None
    docente_nombre: Optional[str] = None
    dia_semana: str
    hora_inicio: str
    hora_fin: str
    aula: str
    creado_en: str
