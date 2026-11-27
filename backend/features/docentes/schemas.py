"""Esquemas Pydantic del Vertical Slice de Docentes."""

from typing import Optional

from pydantic import BaseModel, Field, field_validator

from backend.shared.validators import (
    validar_dni_estricto,
    validar_email_institucional,
)


class DocenteCreateRequest(BaseModel):
    """Datos de entrada para registrar o actualizar un docente."""

    dni: str = Field(..., description="DNI numérico de 7 a 10 dígitos")
    nombre: str = Field(..., min_length=2, max_length=60)
    apellido: str = Field(..., min_length=2, max_length=60)
    legajo: Optional[str] = Field(default=None, max_length=30)
    email: Optional[str] = Field(default="", max_length=100)
    especialidad: str = Field(default="Informática", max_length=80)

    @field_validator("dni")
    @classmethod
    def check_dni(cls, value: str) -> str:
        """Valida DNI numérico institucional."""
        return validar_dni_estricto(value)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: Optional[str]) -> str:
        """Valida el correo cuando se informa explícitamente."""
        if not value or not value.strip():
            return ""
        return validar_email_institucional(value)


class DocenteUpdateRequest(BaseModel):
    """Datos para actualizar parcialmente un docente existente."""

    nombre: Optional[str] = Field(default=None, min_length=2, max_length=60)
    apellido: Optional[str] = Field(default=None, min_length=2, max_length=60)
    legajo: Optional[str] = Field(default=None, max_length=30)
    email: Optional[str] = Field(default=None, max_length=100)
    especialidad: Optional[str] = Field(default=None, max_length=80)
    activo: Optional[bool] = Field(default=None)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: Optional[str]) -> Optional[str]:
        """Valida formato de email si fue provisto."""
        if value is None or not value.strip():
            return value
        return validar_email_institucional(value)


class DocenteResponse(BaseModel):
    """Representación pública de un docente registrado."""

    id: int
    dni: str
    nombre: str
    apellido: str
    nombre_completo: str
    legajo: str
    email: str
    especialidad: str
    activo: bool
    creado_en: str
