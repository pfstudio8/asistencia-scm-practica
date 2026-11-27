"""Esquemas Pydantic del Vertical Slice de Autenticación Multiusuario."""

from typing import Optional

from pydantic import BaseModel, Field, field_validator

from backend.shared.security import ROLES_VALIDOS
from backend.shared.validators import validar_email_institucional


class RegisterRequest(BaseModel):
    """Datos de entrada para registrar una nueva cuenta institucional."""

    username: str = Field(..., min_length=3, max_length=32)
    nombre_completo: str = Field(..., min_length=3, max_length=80)
    email: str = Field(..., min_length=5, max_length=100)
    rol: str = Field(default="Docente", max_length=50)
    password: str = Field(..., min_length=4, max_length=72)

    @field_validator("username")
    @classmethod
    def sanitize_username(cls, value: str) -> str:
        """Elimina espacios externos y prohíbe espacios internos."""
        clean = value.strip()
        if " " in clean:
            raise ValueError(
                "El nombre de usuario no puede contener espacios."
            )
        return clean

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str) -> str:
        """Valida formato de correo institucional."""
        return validar_email_institucional(value)

    @field_validator("rol")
    @classmethod
    def validate_rol(cls, value: str) -> str:
        """Valida que el rol pertenezca al catálogo institucional."""
        clean = value.strip() or "Docente"
        if clean not in ROLES_VALIDOS:
            roles_txt = ", ".join(ROLES_VALIDOS)
            raise ValueError(f"Rol inválido. Roles permitidos: {roles_txt}.")
        return clean


class LoginRequest(BaseModel):
    """Credenciales de ingreso por usuario o correo electrónico."""

    username: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=4, max_length=72)


class UpdateUserRequest(BaseModel):
    """Actualización administrativa de rol o estado activo de un usuario."""

    rol: Optional[str] = Field(default=None, max_length=50)
    activo: Optional[bool] = Field(default=None)

    @field_validator("rol")
    @classmethod
    def validate_rol(cls, value: Optional[str]) -> Optional[str]:
        """Valida el nuevo rol cuando es provisto."""
        if value is None:
            return None
        clean = value.strip()
        if clean not in ROLES_VALIDOS:
            roles_txt = ", ".join(ROLES_VALIDOS)
            raise ValueError(f"Rol inválido. Roles permitidos: {roles_txt}.")
        return clean


class UserProfile(BaseModel):
    """Perfil público de un usuario institucional."""

    id: int
    username: str
    nombre_completo: str
    email: str
    rol: str
    activo: bool = True
    creado_en: str


class UserSummaryItem(UserProfile):
    """Resumen de usuario con conteo de sesiones activas."""

    sesiones_activas: int = 0


class AuthResponse(BaseModel):
    """Respuesta de login/registro con token de sesión multiusuario."""

    mensaje: str
    usuario: UserProfile
    access_token: str
    token_type: str = "bearer"


class LogoutResponse(BaseModel):
    """Confirmación de cierre de sesión."""

    mensaje: str
