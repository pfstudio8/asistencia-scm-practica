"""Pruebas unitarias del módulo backend.shared.validators."""

import pytest

from backend.shared.validators import (
    normalizar_dni,
    validar_dia_semana,
    validar_dni_estricto,
    validar_email_institucional,
    validar_fecha_iso,
    validar_hora_hhmm,
)


def test_normalizar_dni_valido_y_con_espacios():
    """Acepta DNIs de 7 a 10 dígitos limpiando espacios laterales."""
    assert normalizar_dni("40123456") == "40123456"
    assert normalizar_dni("  1234567  ") == "1234567"
    assert normalizar_dni("1234567890") == "1234567890"


def test_normalizar_dni_invalido():
    """Rechaza DNIs cortos, largos, no numéricos o tipos incorrectos."""
    assert normalizar_dni("123456") is None
    assert normalizar_dni("12345678901") is None
    assert normalizar_dni("40A23456") is None
    assert normalizar_dni("") is None
    assert normalizar_dni(None) is None
    assert normalizar_dni(40123456) is None


def test_validar_dni_estricto_lanza_error():
    """Lanza ValueError descriptivo ante DNI inválido."""
    assert validar_dni_estricto(" 40123456 ") == "40123456"
    with pytest.raises(ValueError):
        validar_dni_estricto("abc")


def test_validar_email_institucional():
    """Normaliza correos válidos y rechaza formatos incorrectos."""
    assert validar_email_institucional("  User@SCM.Edu.Ar ") == (
        "user@scm.edu.ar"
    )
    with pytest.raises(ValueError):
        validar_email_institucional("correo-sin-arroba.com")
    with pytest.raises(ValueError):
        validar_email_institucional("user@sinpunto")


def test_validar_hora_hhmm():
    """Acepta HH:MM válido y rechaza horas fuera de rango o mal formadas."""
    assert validar_hora_hhmm("08:30") == "08:30"
    assert validar_hora_hhmm(" 23:59 ") == "23:59"
    with pytest.raises(ValueError):
        validar_hora_hhmm("25:00")
    with pytest.raises(ValueError):
        validar_hora_hhmm("18-00")


def test_validar_fecha_iso():
    """Valida fechas en formato ISO YYYY-MM-DD."""
    assert validar_fecha_iso("2026-11-26") == "2026-11-26"
    with pytest.raises(ValueError):
        validar_fecha_iso("26/11/2026")


def test_validar_dia_semana():
    """Normaliza días válidos con o sin tilde y rechaza días inválidos."""
    assert validar_dia_semana("miercoles") == "Miércoles"
    assert validar_dia_semana("SABADO") == "Sábado"
    assert validar_dia_semana("Lunes") == "Lunes"
    with pytest.raises(ValueError):
        validar_dia_semana("Domingo")
