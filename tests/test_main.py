"""Pruebas unitarias de compatibilidad del módulo main.py (v2.1.0)."""

from main import obtener_reporte_estadistico, registrar_asistencia


def test_registrar_asistencia_dni_valido():
    """Registro exitoso con DNI válido (>= 7 dígitos numéricos)."""
    resultado = registrar_asistencia(
        {"dni": "40123456", "materia": "Programación III"}
    )
    assert resultado is True


def test_registrar_asistencia_dni_con_espacios():
    """Registro exitoso con DNI que contiene espacios laterales."""
    resultado = registrar_asistencia(
        {"dni": "  40123456  ", "materia": "Programación III"}
    )
    assert resultado is True


def test_registrar_asistencia_dni_corto():
    """Rechazo por DNI con longitud menor a 7 dígitos."""
    resultado = registrar_asistencia(
        {"dni": "12345", "materia": "Programación III"}
    )
    assert resultado is False


def test_registrar_asistencia_dni_no_numerico():
    """Rechazo por DNI con caracteres no numéricos."""
    resultado = registrar_asistencia(
        {"dni": "40A23456", "materia": "Programación III"}
    )
    assert resultado is False


def test_registrar_asistencia_dni_invalido_o_vacio():
    """Rechazo si el DNI falta, está vacío o no es cadena de texto."""
    assert registrar_asistencia({"materia": "Programación III"}) is False
    assert registrar_asistencia({"dni": ""}) is False
    assert registrar_asistencia({"dni": 12345678}) is False


def test_obtener_reporte_estadistico():
    """Verificación de estructura y tipos del reporte estadístico."""
    reporte = obtener_reporte_estadistico()
    assert "total_asistencias" in reporte
    assert "detalle" in reporte
    assert isinstance(reporte["detalle"], list)
