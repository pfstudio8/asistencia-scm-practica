"""Esquemas Pydantic del Vertical Slice de Cursos."""

from typing import Optional

from pydantic import BaseModel, Field, field_validator


class CursoCreateRequest(BaseModel):
    """Datos para crear un curso o asignatura con su límite de faltas."""

    codigo: str = Field(..., min_length=2, max_length=24)
    nombre: str = Field(..., min_length=2, max_length=80)
    comision: str = Field(default="3° Año - Comisión A", max_length=60)
    docente_id: Optional[int] = Field(default=None)
    limite_faltas: Optional[float] = Field(default=None, gt=0, le=100)
    cupo_maximo: int = Field(default=40, ge=1, le=500)

    @field_validator("codigo")
    @classmethod
    def normalize_codigo(cls, value: str) -> str:
        """Normaliza el código del curso en mayúsculas sin espacios."""
        clean = value.strip().upper()
        if " " in clean:
            raise ValueError(
                "El código de curso no puede contener espacios."
            )
        return clean


class CursoUpdateRequest(BaseModel):
    """Datos editables de un curso existente."""

    nombre: Optional[str] = Field(default=None, min_length=2, max_length=80)
    comision: Optional[str] = Field(default=None, max_length=60)
    docente_id: Optional[int] = Field(default=None)
    limite_faltas: Optional[float] = Field(default=None, gt=0, le=100)
    cupo_maximo: Optional[int] = Field(default=None, ge=1, le=500)
    activo: Optional[bool] = Field(default=None)


class LimiteFaltasCursoRequest(BaseModel):
    """Actualización dedicada del límite de faltas de un curso."""

    limite_faltas: float = Field(..., gt=0, le=100)


class CursoResponse(BaseModel):
    """Representación de un curso con docente titular y horarios."""

    id: int
    codigo: str
    nombre: str
    comision: str
    docente_id: Optional[int] = None
    docente_nombre: Optional[str] = None
    limite_faltas: float
    cupo_maximo: int
    total_horarios: int = 0
    activo: bool
    creado_en: str
