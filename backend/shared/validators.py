"""Reglas compartidas de validación para el sistema SICA."""

from datetime import datetime
from typing import Optional

DIAS_SEMANA_VALIDOS: tuple[str, ...] = (
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
)

_DIAS_MAP: dict[str, str] = {
    "lunes": "Lunes",
    "martes": "Martes",
    "miercoles": "Miércoles",
    "miércoles": "Miércoles",
    "jueves": "Jueves",
    "viernes": "Viernes",
    "sabado": "Sábado",
    "sábado": "Sábado",
}


def normalizar_dni(dni_raw: object) -> Optional[str]:
    """Valida y normaliza un DNI según reglas institucionales.

    Reglas:
    - Debe ser una cadena de texto (str) no vacía.
    - Se eliminan espacios laterales (.strip()).
    - Debe contener únicamente dígitos numéricos entre 7 y 10 caracteres.
    """
    if not dni_raw or not isinstance(dni_raw, str):
        return None

    dni_limpio = dni_raw.strip()
    if 7 <= len(dni_limpio) <= 10 and dni_limpio.isdigit():
        return dni_limpio

    return None


def validar_dni_estricto(dni_raw: object) -> str:
    """Normaliza el DNI o lanza ValueError descriptivo."""
    dni = normalizar_dni(dni_raw)
    if dni is None:
        raise ValueError(
            "El DNI es obligatorio y debe contener entre 7 y 10 "
            "dígitos numéricos sin puntos ni letras."
        )
    return dni


def validar_email_institucional(email_raw: str) -> str:
    """Normaliza y valida el formato básico de un correo electrónico."""
    clean = email_raw.strip().lower()
    if "@" not in clean:
        raise ValueError("Ingresá un correo electrónico institucional válido.")
    local_part, domain = clean.rsplit("@", 1)
    if not local_part or "." not in domain or domain.startswith("."):
        raise ValueError("Ingresá un correo electrónico institucional válido.")
    return clean


def validar_hora_hhmm(hora_raw: str) -> str:
    """Valida que la hora tenga formato estricto HH:MM (00:00 a 23:59)."""
    clean = hora_raw.strip()
    try:
        parsed = datetime.strptime(clean, "%H:%M")
    except ValueError as exc:
        raise ValueError(
            "El horario debe tener formato HH:MM válido (ej. 18:00)."
        ) from exc
    return parsed.strftime("%H:%M")


def validar_fecha_iso(fecha_raw: str) -> str:
    """Valida que la fecha tenga formato ISO YYYY-MM-DD."""
    clean = fecha_raw.strip()
    try:
        parsed = datetime.strptime(clean, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(
            "La fecha debe tener formato ISO YYYY-MM-DD (ej. 2026-11-26)."
        ) from exc
    return parsed.strftime("%Y-%m-%d")


def validar_dia_semana(dia_raw: str) -> str:
    """Valida y normaliza un día de la semana habilitado para cursada."""
    clean = dia_raw.strip().lower()
    if clean not in _DIAS_MAP:
        dias_txt = ", ".join(DIAS_SEMANA_VALIDOS)
        raise ValueError(f"Día inválido. Días permitidos: {dias_txt}.")
    return _DIAS_MAP[clean]
